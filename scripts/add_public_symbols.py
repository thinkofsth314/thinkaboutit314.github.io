"""Add real handwritten integral / sum / pi / sqrt images to raw->dataset.

Source used for the delivered supplement
----------------------------------------
Xai Nano, "Handwritten math symbols dataset" (Kaggle, 2017):
https://www.kaggle.com/datasets/xainano/handwrittenmathsymbols
Kaggle API metadata at retrieval: licenseName "CC0: Public Domain"; the page
also states that the images were parsed/extracted from CROHME and that
commercial rights cannot be granted. CROHME data is research-only. Use this
supplement for the non-commercial course project with attribution.

The Kaggle archive contains a nested data.rar with the full extracted_images
tree. Only four class folders are needed: int, sum, pi, sqrt (source names).
They are mapped to our canonical folder names integral, sum, pi, sqrt.

What is kept
------------
The source contains many byte/pixel-identical copies. We hash each 45x45
grayscale pixel array, keep one canonical file, then apply conservative
quality screens per class (see `quality_ok`). Flagged shapes are not deleted
from the source; they are simply not copied into the supplement. For sqrt
there are more clean unique samples than needed, so 500 are sampled with a
fixed seed. The other three classes keep all clean unique samples.

What is changed
---------------
For visual compatibility with the existing raw folders, each thin black
45x45 CROHME glyph is cropped to ink, enlarged with Lanczos interpolation,
lightly smoothed to remove staircase aliasing, and placed on a white RGB
canvas saved as JPEG (~155x135). No synthetic glyph, font, rotation, elastic
distortion or label change is introduced.

Usage:
    python scripts/add_public_symbols.py --source-dir path/to/extracted_images
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import random
import shutil
import sys
from collections import Counter
from pathlib import Path

import numpy as np
from PIL import Image, ImageFilter

ROOT = Path(__file__).resolve().parents[1]
DATASET = ROOT / "data" / "raw" / "handwritten_math_symbols" / "dataset"
PROVENANCE_DIR = ROOT / "data" / "raw" / "crohme_supplement"
SOURCE_TO_TARGET = {"int": "integral", "sum": "sum", "pi": "pi", "sqrt": "sqrt"}
# Canvas sizes already present among the original RGB/JPEG raw pictures.
JPG_SIZES = [(155, 135), (155, 135), (155, 135), (155, 140), (150, 135), (155, 137)]
SQRT_KEEP = 500


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def components(mask: np.ndarray) -> list[int]:
    """8-connected component areas using only numpy/python (45x45 inputs)."""
    h, w = mask.shape
    seen = np.zeros(mask.shape, dtype=bool)
    areas: list[int] = []
    for yy, xx in zip(*np.nonzero(mask)):
        if seen[yy, xx]:
            continue
        seen[yy, xx] = True
        stack = [(int(yy), int(xx))]
        area = 0
        while stack:
            y, x = stack.pop()
            area += 1
            for dy in (-1, 0, 1):
                for dx in (-1, 0, 1):
                    ny, nx = y + dy, x + dx
                    if 0 <= ny < h and 0 <= nx < w and mask[ny, nx] and not seen[ny, nx]:
                        seen[ny, nx] = True
                        stack.append((ny, nx))
        areas.append(area)
    return areas


def measure(gray: np.ndarray) -> dict:
    mask = gray < 160
    ys, xs = np.nonzero(mask)
    if len(xs) == 0:
        return {"ink": 0, "bbox_w": 0, "bbox_h": 0, "aspect": 0.0, "components": 0, "small": 0}
    w = int(xs.max() - xs.min() + 1)
    h = int(ys.max() - ys.min() + 1)
    areas = components(mask)
    return {"ink": int(mask.sum()), "bbox_w": w, "bbox_h": h, "aspect": w / h, "components": len(areas), "small": sum(a < 4 for a in areas)}


def quality_ok(cls: str, m: dict) -> bool:
    """Conservative, class-specific screens for malformed/contaminated glyphs.

    Thresholds were chosen after inspecting distributions and flagged outliers.
    They intentionally reject some unusual-but-valid shapes; this favours a
    clean teaching dataset over squeezing in every possible writing variant.
    """
    if cls == "int":
        return not (m["aspect"] > 0.55 or m["bbox_w"] > 28 or m["ink"] > 82)
    if cls == "sum":
        return not (m["aspect"] > 1.40 or m["aspect"] < 0.60 or m["components"] >= 3 or m["bbox_h"] < 28 or m["ink"] > 170)
    if cls == "pi":
        return not (m["aspect"] > 1.90 or m["aspect"] < 0.65 or m["components"] >= 4 or m["bbox_h"] < 18 or m["ink"] > 150 or m["bbox_w"] < 30)
    if cls == "sqrt":
        return not (m["aspect"] > 4.5 or m["aspect"] < 1.0 or m["bbox_h"] < 10 or m["components"] > 1 or m["small"] > 0 or m["ink"] < 56 or m["ink"] > 110)
    raise ValueError(cls)


def render(raw_gray: Image.Image, width: int, height: int, long_side: int, jitter: tuple[int, int], rng: random.Random) -> Image.Image:
    """Enlarge a genuine handwritten glyph to the style of the RGB/JPG raw family."""
    a = np.asarray(raw_gray, dtype=np.float32)
    ink = np.clip((255.0 - a) / 255.0, 0.0, 1.0)
    ink = np.where(ink < 0.08, 0.0, ink)  # remove JPEG background speckle
    ys, xs = np.nonzero(ink > 0.12)
    if len(xs) == 0:
        raise ValueError("empty glyph")
    crop = ink[int(ys.min()) : int(ys.max()) + 1, int(xs.min()) : int(xs.max()) + 1]
    ch, cw = crop.shape
    src = Image.fromarray(np.clip(np.round(crop * 255.0), 0, 255).astype(np.uint8), mode="L")
    scale = long_side / max(cw, ch)
    nw, nh = max(1, int(round(cw * scale))), max(1, int(round(ch * scale)))
    nw, nh = min(nw, width - 16), min(nh, height - 16)
    up = np.asarray(src.resize((nw, nh), Image.Resampling.LANCZOS), dtype=np.float32) / 255.0
    up = np.clip(up, 0.0, 1.0)
    # Smooth pixel staircases, then re-sharpen with a soft logistic edge so the
    # result is antialiased like a pen stroke rather than a pixel-art sprite.
    sigma = max(0.45, 0.28 * long_side / max(cw, ch))
    blur = np.asarray(Image.fromarray(np.clip(np.round(up * 255.0), 0, 255).astype(np.uint8), mode="L").filter(ImageFilter.GaussianBlur(sigma)), dtype=np.float32) / 255.0
    blur = blur / max(1e-6, float(blur.max()))
    alpha = 1.0 / (1.0 + np.exp(-12.0 * (blur - 0.40)))
    alpha = np.where(alpha < 0.015, 0.0, alpha)
    glyph = Image.fromarray(np.clip(np.round(255.0 * (1.0 - alpha)), 0, 255).astype(np.uint8), mode="L")
    canvas = Image.new("RGB", (width, height), "white")
    dx = (width - nw) // 2 + jitter[0]
    dy = (height - nh) // 2 + jitter[1]
    dx = max(4, min(width - nw - 4, dx))
    dy = max(4, min(height - nh - 4, dy))
    canvas.paste(glyph.convert("RGB"), (dx, dy))
    return canvas


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--source-dir", required=True, help="解压后的 extracted_images 目录，下含 int/ sum/ pi/ sqrt/")
    parser.add_argument("--output-root", default=str(DATASET))
    parser.add_argument("--provenance-dir", default=str(PROVENANCE_DIR))
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--force", action="store_true", help="仅覆盖本脚本生成的四个目标子目录，不触碰原有类别")
    args = parser.parse_args()
    src_root = Path(args.source_dir)
    out_root = Path(args.output_root)
    prov_dir = Path(args.provenance_dir)
    rng = random.Random(args.seed)

    # Inventory + exact pixel dedup + quality screens happen before touching output.
    selected: dict[str, list[tuple[Path, Image.Image, str, dict]]] = {}
    stats: dict[str, Counter] = {}
    for src_cls, target_cls in SOURCE_TO_TARGET.items():
        folder = src_root / src_cls
        files = sorted(folder.glob("*.jpg"))
        if not files:
            raise SystemExit(f"未找到源图：{folder}")
        seen: set[str] = set()
        clean: list[tuple[Path, Image.Image, str, dict]] = []
        counter: Counter = Counter()
        for p in files:
            with Image.open(p) as raw:
                gray = raw.convert("L")
                arr = np.asarray(gray, dtype=np.uint8)
            digest = hashlib.sha256(arr.tobytes()).hexdigest()
            counter["source_files"] += 1
            if digest in seen:
                counter["duplicate_pixel_arrays_removed"] += 1
                continue
            seen.add(digest)
            counter["unique_pixel_arrays"] += 1
            m = measure(arr)
            if not quality_ok(src_cls, m):
                counter["failed_quality_screen"] += 1
                continue
            clean.append((p, gray.copy(), digest, m))
        counter["clean_unique"] = len(clean)
        if src_cls == "sqrt" and len(clean) > SQRT_KEEP:
            # Keep all quality-passing rows deterministic across runs.
            picks = sorted(rng.sample(range(len(clean)), SQRT_KEEP))
            chosen = [clean[i] for i in picks]
            counter["not_selected_clean_surplus"] = len(clean) - SQRT_KEEP
        else:
            chosen = clean
        selected[target_cls] = chosen
        stats[target_cls] = counter
        print(f"{src_cls:4s} -> {target_cls:8s}: {dict(counter)}; selected={len(chosen)}", flush=True)

    # Guard original folders: only the four new canonical names are writable.
    for target_cls in SOURCE_TO_TARGET.values():
        target = out_root / target_cls
        if target.exists() and any(target.iterdir()) and not args.force:
            raise SystemExit(f"{target} 已存在且非空；为保护已有数据不覆盖。确认是此前本脚本生成的可加 --force。")

    prov_rows: list[dict] = []
    for target_cls, chosen in selected.items():
        target = out_root / target_cls
        if target.exists():
            for child in target.iterdir():
                if child.is_file() and child.name.startswith("crohme_"):
                    child.unlink()
                else:
                    raise SystemExit(f"{target} 含非本脚本文件 {child.name}，停止以免误删。")
        target.mkdir(parents=True, exist_ok=True)
        for p, gray, src_digest, m in chosen:
            width, height = rng.choice(JPG_SIZES)
            # Vertical/tall glyphs get a similarly long major dimension as the
            # original JPEG screenshots; variation mimics natural capture.
            long_side = rng.randint(98, 116)
            jitter = (rng.randint(-4, 4), rng.randint(-4, 4))
            out_image = render(gray, width, height, long_side, jitter, rng)
            out_name = f"crohme_{p.stem}.jpg"
            out_path = target / out_name
            out_image.save(out_path, format="JPEG", quality=90, optimize=True, subsampling=0)
            prov_rows.append(
                {
                    "target_class": target_cls,
                    "source_class": p.parent.name,
                    "source_filename": p.name,
                    "source_unique_pixel_sha256": src_digest,
                    "output_filename": out_name,
                    "output_sha256": sha256(out_path.read_bytes()),
                    "format": "RGB JPEG",
                    "width": width,
                    "height": height,
                    "source_ink_pixels": m["ink"],
                    "source_bbox_wh": f'{m["bbox_w"]}x{m["bbox_h"]}',
                    "source_components": m["components"],
                }
            )
        print(f"  wrote {target}: {len(chosen)} images", flush=True)

    prov_dir.mkdir(parents=True, exist_ok=True)
    with (prov_dir / "provenance.csv").open("w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=list(prov_rows[0].keys()))
        w.writeheader()
        w.writerows(prov_rows)
    (prov_dir / "README.txt").write_text(
        "CROHME-derived handwritten supplement for raw->dataset\n"
        "======================================================\n"
        "Source: Xai Nano, 'Handwritten math symbols dataset' (Kaggle, 2017).\n"
        "URL: https://www.kaggle.com/datasets/xainano/handwrittenmathsymbols\n"
        "Kaggle API metadata: licenseName='CC0: Public Domain'. The dataset page also\n"
        "states it was parsed/extracted from CROHME and that commercial rights cannot\n"
        "be granted. CROHME data is available for research use only. Use this\n"
        "supplement for the non-commercial course project and cite the source.\n"
        "Archive used: xainano/handwrittenmathsymbols via Kaggle API, extracted\n"
        "from the nested data.rar -> extracted_images/{int,sum,pi,sqrt}.\n"
        "Output folder mapping: int->integral, sum->sum, pi->pi, sqrt->sqrt.\n"
        "Transformation: deduplicate identical 45x45 pixel arrays -> quality screens\n"
        "-> crop ink -> Lanczos enlarge -> light Gaussian smoothing with logistic\n"
        "antialias -> white RGB canvas -> JPEG quality 90. No synthetic glyphs,\n"
        "fonts, rotations or label changes. Appearance is intentionally normalised\n"
        "towards the original raw RGB/JPG family (~155x135, white background).\n"
        "provenance.csv maps every output back to its source filename and pixel hash.\n"
        f"Sampling: all clean unique images for int, sum and pi; {SQRT_KEEP} clean unique\n"
        f"sqrt images sampled with seed={args.seed}. Quality-passing surplus was not copied.\n",
        encoding="utf-8",
    )
    print(f"provenance -> {prov_dir / 'provenance.csv'} ({len(prov_rows)} rows)")


if __name__ == "__main__":
    main()
