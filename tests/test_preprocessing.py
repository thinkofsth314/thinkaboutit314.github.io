import sys
import unittest
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from mathassistant.preprocessing import (  # noqa: E402
    BlankImageError,
    CANVAS,
    CONTENT,
    extract_ink,
    preprocess_image,
)


def drawn(background="white", foreground="black", mode="RGB", size=(240, 220)):
    image = Image.new(mode, size, background)
    d = ImageDraw.Draw(image)
    # A plus sign with strokes well inside the border.
    d.line([(60, 110), (180, 110)], fill=foreground, width=14)
    d.line([(120, 55), (120, 165)], fill=foreground, width=14)
    return image


class PreprocessingTests(unittest.TestCase):
    def test_output_contract(self):
        out = preprocess_image(drawn())
        self.assertEqual(out.canonical.shape, (CANVAS, CANVAS))
        self.assertEqual(out.canonical.dtype, np.float32)
        self.assertEqual(out.preview.dtype, np.uint8)
        self.assertGreater(float(out.canonical.max()), 0.9)
        self.assertGreaterEqual(float(out.canonical.min()), 0.0)
        self.assertLessEqual(float(out.canonical.max()), 1.0)
        self.assertEqual(out.source_polarity, "light_background")

    def test_light_and_dark_board_are_equivalent(self):
        light = preprocess_image(drawn("white", "black"))
        dark = preprocess_image(drawn("black", "white"))
        self.assertEqual(dark.source_polarity, "dark_background")
        self.assertGreater(float(np.corrcoef(light.canonical.ravel(), dark.canonical.ravel())[0, 1]), 0.985)
        self.assertLess(float(np.abs(light.canonical - dark.canonical).mean()), 0.015)

    def test_transparent_sketchpad_canvas_uses_alpha_as_ink(self):
        # RGBA transparent background, dark semi-opaque strokes, like a web canvas export.
        rgba = Image.new("RGBA", (260, 240), (0, 0, 0, 0))
        draw = ImageDraw.Draw(rgba)
        draw.line([(55, 125), (205, 125)], fill=(20, 20, 20, 255), width=16)
        draw.line([(130, 45), (130, 190)], fill=(20, 20, 20, 255), width=16)
        out = preprocess_image(rgba)
        self.assertEqual(out.source_polarity, "transparent")
        self.assertGreater(float(out.canonical.mean()), 0.05)
        # Opaque RGBA must be routed through luminance logic instead.
        opaque = Image.new("RGBA", (260, 240), (254, 252, 245, 255))
        ImageDraw.Draw(opaque).rectangle((60, 100, 200, 120), fill=(10, 10, 10, 255))
        res = extract_ink(opaque)
        self.assertEqual(res.polarity, "light_background")

    def test_blank_inputs_raise_clear_error(self):
        for img in [Image.new("RGB", (200, 200), "white"), Image.new("RGB", (200, 200), "black"), Image.new("RGBA", (200, 200), (0, 0, 0, 0))]:
            with self.subTest(mode=img.mode), self.assertRaises(BlankImageError):
                preprocess_image(img)

    def test_aspect_ratio_crop_and_centering(self):
        image = Image.new("RGB", (320, 200), "white")
        ImageDraw.Draw(image).rectangle((30, 92, 290, 108), fill="black")  # wide minus
        out = preprocess_image(image)
        ys, xs = np.nonzero(out.canonical > 0.12)
        self.assertLessEqual(int(xs.max() - xs.min() + 1), CONTENT)
        self.assertGreater(int(xs.max() - xs.min() + 1), int((ys.max() - ys.min() + 1) * 4))
        self.assertLessEqual(abs((xs.max() + xs.min()) / 2 - (CANVAS - 1) / 2), 1.0)
        self.assertLessEqual(abs((ys.max() + ys.min()) / 2 - (CANVAS - 1) / 2), 1.0)

    def test_canvas_size_and_position_invariance(self):
        a = Image.new("RGB", (180, 180), "white")
        ImageDraw.Draw(a).ellipse((55, 30, 125, 140), outline="black", width=10)
        b = Image.new("RGB", (900, 700), "white")
        ImageDraw.Draw(b).ellipse((430, 120, 710, 560), outline="black", width=24)
        ca, cb = preprocess_image(a).canonical, preprocess_image(b).canonical
        # Stroke thickness relative to glyph size differs slightly between the two drawings.
        self.assertGreater(float(np.corrcoef(ca.ravel(), cb.ravel())[0, 1]), 0.80)

    def test_invalid_type(self):
        with self.assertRaises(ValueError):
            preprocess_image(object())


if __name__ == "__main__":
    unittest.main()
