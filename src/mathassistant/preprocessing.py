"""Turn heterogeneous inputs into the canonical 28×28 ink image.

Both the data pipeline and the web app call this module. That is deliberate:
training/serving preprocessing drift is a common source of mysterious failures.

Canonical form
--------------
* grayscale ink map, bright = ink (1.0), background = 0.0
* crop to the ink bounding box, keep aspect ratio, fit longest side to 20 px
* center on a 28×28 black canvas
* raw value range [0, 1]; per-model standardization happens at inference
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import numpy as np
from PIL import Image, ImageOps

CANVAS = 28
CONTENT = 20


class BlankImageError(ValueError):
    """The input has no usable strokes."""


class UnsupportedImageError(ValueError):
    """The input cannot be decoded as an image."""


@dataclass
class InkResult:
    """Float ink map in [0, 1] at the original resolution."""

    ink: np.ndarray
    polarity: str  # "light_background" | "dark_background" | "transparent"


@dataclass
class PreprocessResult:
    canonical: np.ndarray  # float32 [28, 28], 0 background .. 1 ink
    preview: np.ndarray  # uint8 [28, 28], for humans (ink bright on dark)
    source_polarity: str
    bbox_wh: tuple[int, int]

    def normalized(self, mean: float | list[float], std: float | list[float]) -> np.ndarray:
        m = np.asarray(mean, dtype=np.float32)
        s = np.asarray(std, dtype=np.float32)
        return ((self.canonical - m) / s).astype(np.float32)


def _as_rgb_or_gray(image: Image.Image) -> Image.Image:
    if not isinstance(image, Image.Image):
        raise UnsupportedImageError("需要 PIL.Image 输入")
    # Handle EXIF-rotated phone photos. Some in-memory images have no EXIF.
    try:
        image = ImageOps.exif_transpose(image)
    except Exception:
        pass
    if image.mode in {"RGBA", "LA", "PA"} or (image.mode == "P" and "transparency" in image.info):
        image = image.convert("RGBA")
    elif image.mode not in {"L", "RGB"}:
        image = image.convert("RGB")
    return image


def extract_ink(image: Image.Image) -> InkResult:
    """Extract a bright-on-dark ink map and estimate background polarity.

    * Transparent canvas (Gradio Sketchpad): alpha channel is stroke coverage.
    * Opaque light paper: ink is darker than the border background.
    * Opaque dark board / MNIST: ink is brighter than the border background.
    """
    img = _as_rgb_or_gray(image)
    if img.mode == "RGBA":
        rgba = np.asarray(img, dtype=np.float32)
        alpha = rgba[..., 3]
        if float(alpha.min()) < 250.0:
            ink = alpha / 255.0
            return InkResult(ink=ink, polarity="transparent")
        # Fully opaque RGBA: fall through using its RGB channels.
        img = img.convert("RGB")

    gray = np.asarray(img.convert("L"), dtype=np.float32)
    if gray.ndim != 2 or min(gray.shape) < 2:
        raise UnsupportedImageError("图像尺寸过小")

    border = np.concatenate(
        [gray[0, :], gray[-1, :], gray[1:-1, 0], gray[1:-1, -1]]
    )
    background = float(np.median(border))
    if background >= 127.0:
        # Light paper: distance below local background is ink.
        raw = np.clip(background - gray, 0.0, 255.0)
        polarity = "light_background"
    else:
        # Dark board / white-on-black dataset image.
        raw = np.clip(gray - background, 0.0, 255.0)
        polarity = "dark_background"
    if float(raw.max()) < 24.0:
        raise BlankImageError("检测不到有效笔画（画布为空、对比度过低或只有背景）")
    return InkResult(ink=(raw / 255.0).astype(np.float32), polarity=polarity)


def canonicalize_ink(ink: np.ndarray, *, source_polarity: str = "ink_map") -> PreprocessResult:
    """Crop, aspect-preserving resize and center an existing ink map."""
    ink = np.asarray(ink, dtype=np.float32)
    if ink.ndim != 2:
        raise ValueError(f"ink 必须是二维数组，收到 {ink.shape}")
    if ink.size == 0:
        raise BlankImageError("空图像")
    ink = np.clip(ink, 0.0, 1.0)
    # Remove faint paper/scan noise before finding the glyph.
    ink = np.where(ink < 0.06, 0.0, ink)
    peak = float(ink.max()) if ink.size else 0.0
    if peak <= 0.0:
        raise BlankImageError("检测不到有效笔画")
    ink = ink / peak
    active = ink > 0.12
    if int(active.sum()) < 4:
        raise BlankImageError("笔画太少，请把符号写大一些")

    ys, xs = np.nonzero(active)
    y0, y1 = int(ys.min()), int(ys.max()) + 1
    x0, x1 = int(xs.min()), int(xs.max()) + 1
    crop = ink[y0:y1, x0:x1]
    h, w = crop.shape

    # Padding by one pixel avoids LANCZOS clipping at the crop border.
    work = np.pad(crop, ((1, 1), (1, 1)), mode="constant")
    scale = CONTENT / max(h, w)
    new_w = max(1, int(round(w * scale)))
    new_h = max(1, int(round(h * scale)))
    # Pillow's LANCZOS works on 8-bit images; keep enough precision here.
    work_u8 = np.clip(np.round(work * 255.0), 0, 255).astype(np.uint8)
    resized = Image.fromarray(work_u8, mode="L").resize((new_w, new_h), Image.Resampling.LANCZOS)
    glyph = np.asarray(resized, dtype=np.float32) / 255.0
    glyph = np.clip(glyph, 0.0, 1.0)
    # LANCZOS ringing can make otherwise-zero surroundings non-zero; clear haze.
    glyph = np.where(glyph < 0.035, 0.0, glyph)
    if float(glyph.max()) > 0:
        glyph = glyph / float(glyph.max())

    canvas = np.zeros((CANVAS, CANVAS), dtype=np.float32)
    top = (CANVAS - new_h) // 2
    left = (CANVAS - new_w) // 2
    canvas[top : top + new_h, left : left + new_w] = glyph
    preview = np.clip(np.round(canvas * 255.0), 0, 255).astype(np.uint8)
    return PreprocessResult(
        canonical=canvas,
        preview=preview,
        source_polarity=source_polarity,
        bbox_wh=(int(w), int(h)),
    )


def preprocess_image(image: Image.Image) -> PreprocessResult:
    """Public entry point used by the Gradio app for both board and upload."""
    ink = extract_ink(image)
    result = canonicalize_ink(ink.ink, source_polarity=ink.polarity)
    # Transparent sketches: faint only by coverage; require a meaningful glyph.
    if ink.polarity == "transparent":
        coverage = (np.asarray(image.convert("RGBA"))[..., 3] > 32).mean()
        if coverage < 0.0005:
            raise BlankImageError("画布几乎为空，请先写一个符号")
    return result


def as_pil_preview(result: PreprocessResult, size: int = 280) -> Image.Image:
    """Enlarge nearest-neighbour pixels for transparent explanation to users."""
    return Image.fromarray(result.preview, mode="L").resize((size, size), Image.Resampling.NEAREST)


def describe(result: PreprocessResult | None) -> dict[str, Any] | None:
    if result is None:
        return None
    return {
        "canonical_shape": list(result.canonical.shape),
        "source_polarity": result.source_polarity,
        "bbox_wh": list(result.bbox_wh),
        "ink_mean": float(result.canonical.mean()),
        "ink_min": float(result.canonical.min()),
        "ink_max": float(result.canonical.max()),
    }
