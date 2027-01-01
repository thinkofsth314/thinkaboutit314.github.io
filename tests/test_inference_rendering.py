import csv
import json
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from mathassistant.inference import EXPERIMENTS, ModelService  # noqa: E402
from mathassistant.preprocessing import BlankImageError  # noqa: E402
from mathassistant.rendering import (  # noqa: E402
    comparison_chart_bytes,
    comparison_chart_svg,
    render_analysis_html,
    render_error,
    render_result_html,
)
from mathassistant.taxonomy import FULL25, PROFILES, get_classes, keys_for  # noqa: E402


class TaxonomyTests(unittest.TestCase):
    def test_counts_and_overlap(self):
        self.assertEqual(len(PROFILES["public15"]), 15)
        self.assertEqual(len(PROFILES["core16"]), 16)
        self.assertEqual(len(FULL25), 25)
        self.assertEqual([s.key for s in PROFILES["core16"]][-1], "pi")
        self.assertNotIn("decimal_point", keys_for("full25"))
        self.assertNotIn("pi", keys_for("public15"))


class ServiceAndRenderingTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.models_dir = ROOT / "models"
        cls.service = ModelService(cls.models_dir, "public15")
        cls.image = Image.new("RGB", (240, 240), "white")
        draw = ImageDraw.Draw(cls.image)
        draw.line([(55, 135), (185, 135)], fill="black", width=13)
        draw.line([(80, 175), (180, 175)], fill="black", width=13)  # rough equals sign

    def test_missing_directory_reports_unavailable_instead_of_faking(self):
        svc = ModelService(ROOT / "does-not-exist", "public15")
        self.assertFalse(svc.has_models)
        self.assertEqual(set(svc.unavailable), set(EXPERIMENTS))
        with self.assertRaises(RuntimeError):
            svc.predict(self.image)

    def test_real_forward_pass_probabilities(self):
        if not self.service.has_models:
            self.skipTest(f"权重尚未训练：{self.service.unavailable}")
        prep, bundle = self.service.predict(self.image, primary="mlp", top_k=3)
        self.assertEqual(prep.canonical.shape, (28, 28))
        self.assertEqual(len(bundle.top3), 3)
        confs = [r["confidence"] for r in bundle.top3]
        self.assertEqual(confs, sorted(confs, reverse=True))
        self.assertAlmostEqual(bundle.primary.confidence, confs[0], places=12)
        for p in bundle.predictions:
            probs = np.asarray(p.probabilities)
            self.assertEqual(probs.shape, (len(self.service.classes),))
            self.assertTrue(np.all(probs >= 0) and np.all(probs <= 1))
            self.assertAlmostEqual(float(probs.sum()), 1.0, places=5)
            self.assertAlmostEqual(float(probs.max()), p.confidence, places=7)
            self.assertGreater(p.latency_ms, 0.0)
        self.assertEqual(bundle.primary_experiment, "mlp")

    def test_blank_raises_before_any_model(self):
        if not self.service.has_models:
            self.skipTest("权重尚未训练")
        with self.assertRaises(BlankImageError):
            self.service.predict(Image.new("RGB", (200, 200), "white"))

    def test_unknown_primary_rejected(self):
        if not self.service.has_models:
            self.skipTest("权重尚未训练")
        with self.assertRaises(ValueError):
            self.service.predict(self.image, primary="not-a-model")

    def test_html_and_svg_escaping(self):
        err = render_error("标题", "<script>alert(1)</script>")
        self.assertNotIn("<script>", err)
        self.assertIn("&lt;script&gt;", err)
        if not self.service.has_models:
            self.skipTest("权重尚未训练")
        prep, bundle = self.service.predict(self.image, primary="mlp")
        html = render_result_html(bundle)
        self.assertIn("TOP-3", html)
        self.assertIn(bundle.primary.title, html)
        svg = comparison_chart_svg(self.service, bundle)
        root = ET.fromstring(svg)
        self.assertTrue(root.tag.endswith("svg"))
        self.assertEqual(len(root.findall(".//{http://www.w3.org/2000/svg}svg")), 0)
        html2 = render_analysis_html(bundle, comparison_chart_bytes(self.service, bundle), prep)
        self.assertIn("data:image/svg+xml;base64,", html2)
        self.assertIn("28 × 28 × 1", html2)

    def test_save_case_writes_reconstructable_artifacts(self):
        if not self.service.has_models:
            self.skipTest("权重尚未训练")
        prep, bundle = self.service.predict(self.image, primary="cnn" if "cnn" in self.service.available else "mlp")
        with tempfile.TemporaryDirectory() as td:
            saved = self.service.save_case(td, self.image, prep, bundle, chart_png=comparison_chart_bytes(self.service, bundle))
            for name in ["input_original.png", "model_input_x10.png", "comparison.svg", "prediction.json"]:
                self.assertTrue((saved / name).is_file(), name)
            record = json.loads((saved / "prediction.json").read_text(encoding="utf-8"))
            self.assertEqual(record["case_id"], bundle.case_id)
            self.assertEqual(record["models"][0]["experiment"], "mlp")
            with (Path(td) / "index.csv").open(encoding="utf-8-sig") as f:
                rows = list(csv.DictReader(f))
            self.assertEqual(len(rows), 1)
            self.assertEqual(rows[0]["case_id"], bundle.case_id)


if __name__ == "__main__":
    unittest.main()
