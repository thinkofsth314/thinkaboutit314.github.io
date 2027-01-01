"""Pen input, optional weights, segmentation and benchmark separation."""
import json
from pathlib import Path
import sys
import tempfile
import unittest

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/"scripts"))
sys.path.insert(0, str(ROOT/"src"))
from evaluate_handwriting import samples, SPLITS
from evaluate_ink import expressions
from mathassistant.expression import _pen_groups
from mathassistant.inference import ModelService
from mathassistant.pad import pad_image


class PenTests(unittest.TestCase):
    def test_blank_and_dot(self):
        self.assertIsNone(pad_image("[]"))
        image = pad_image("[[[30,30],[50,50]],[[170,180]]]")
        self.assertEqual((image.mode, image.size), ("L", (360,360)))
        self.assertEqual([image.getpixel(p) for p in [(40,40),(170,180),(0,0)]], [0,0,255])

    def test_malformed_and_oversized(self):
        for s in ("x", None, "{}", "[[]]", "[[[true,2]]]", "[[[360,0]]]",
                  "[[[1,-1]]]", json.dumps([[[2,3]]*12001])):
            with self.assertRaises(ValueError):
                pad_image(s)

    def test_split_stacked_scripts_but_keep_equal(self):
        base = [[[10,85],[70,205]]]
        scripts = [[[84,44],[110,95]], [[86,192],[114,243]]]
        equal = [[[90,123],[133,123]], [[90,154],[133,154]]]
        self.assertEqual(len(_pen_groups(None,[base,scripts],"ink")),3)
        self.assertEqual(len(_pen_groups(None,[base,equal],"ink")),2)

    def test_optional_model(self):
        with tempfile.TemporaryDirectory() as p:
            empty = ModelService(Path(p)/"models_math170","math170",include_ink=True)
            self.assertNotIn("ink", empty.specs)
        if not (ROOT/"models_math170_ink/cnn.pt").is_file():
            self.skipTest("Pen weights not installed")
        full = ModelService(ROOT/"models_math170","math170",include_ink=True)
        self.assertIn("ink", full.available)
        self.assertEqual(len(full.classes),170)

    def test_benchmark_isolation(self):
        old = [(uid,label) for split in SPLITS for _,uid,label,_ in samples(split)]
        rows = list(old)
        for split,count in (("validation",60),("unseen",100)):
            current = [(uid,label) for uid,label,_ in expressions(split)]
            self.assertEqual(len(current),count)
            rows.extend(current)
        self.assertEqual(len({i for i,_ in rows}),240)
        self.assertEqual(len({label for _,label in rows}),240)

    @unittest.skipUnless((ROOT/"data/processed/ink170/dataset.npz").exists(), "Training data not bundled")
    def test_excluded_sources(self):
        with np.load(ROOT/"data/processed/ink170/dataset.npz") as d:
            train = set(d["train_ids"])
            val = set(d["val_ids"])
            self.assertFalse(train & val)
        bench = {uid:label for s in ("validation","unseen") for uid,label,_ in expressions(s)}
        bench.update({uid:label for s in SPLITS for _,uid,label,_ in samples(s)})
        self.assertTrue(set(bench).isdisjoint(train | val))
        raw = ROOT/"data/raw/mathwriting"
        if (raw/"lines.json").exists():
            labels = json.loads((raw/"lines.json").read_text(encoding="utf8"))
            parents = {json.loads(row)["sourceSampleId"] for row in
                       (raw/"symbols.jsonl").read_text(encoding="utf8").splitlines()}
            self.assertTrue(parents.isdisjoint(bench))
            self.assertTrue(set(bench.values()).isdisjoint(labels[i] for i in train if i in labels))


if __name__ == "__main__":
    unittest.main()
