"""Regression tests for the optional math90 data profile."""
import csv
import hashlib
import sys
import unittest
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from mathassistant.taxonomy import FULL25, HAND23, MATH90, keys_for, symbols_from_keys

DATA = ROOT / "data/processed"


class Math90Tests(unittest.TestCase):
    def test_class_contract(self):
        keys = keys_for("math90")
        self.assertEqual(MATH90[:23], HAND23)
        self.assertEqual(len(set(keys)), 90)
        self.assertTrue({s.key for s in FULL25}.issubset(keys))
        self.assertEqual([s.key for s in symbols_from_keys(keys)], keys)

    @unittest.skipUnless((DATA / "math90/dataset.npz").exists(), "Run prepare_math90.py first")
    def test_archive(self):
        with (DATA / "math90/manifest.csv").open(encoding="utf-8-sig", newline="") as f:
            manifest = list(csv.DictReader(f))
        seen = set()
        with np.load(DATA / "hand23/dataset.npz") as old, np.load(DATA / "math90/dataset.npz") as new:
            for split in ("train", "val", "test"):
                for suffix in ("_images", "_labels"):
                    key = split + suffix
                    np.testing.assert_array_equal(new[key][:len(old[key])], old[key])
                x, y = new[split+"_images"], new[split+"_labels"]
                self.assertEqual(x.shape, (len(y), 28, 28))
                self.assertEqual(x.dtype, np.uint8)
                self.assertEqual(y.dtype, np.int64)
                self.assertEqual(set(y), set(range(90)))
                self.assertTrue((x.max(axis=(1, 2)) > 0).all())
                rows = [r for r in manifest if r["split"] == split]
                for i, (r, image, label) in enumerate(zip(rows, x, y, strict=True)):
                    self.assertEqual(i, int(r["position"]))
                    self.assertEqual(r["label"], MATH90[label].key)
                    h = hashlib.sha256(image.tobytes()).hexdigest()
                    self.assertEqual(h, r["pixel_sha256"])
                    self.assertNotIn(h, seen)
                    seen.add(h)
        self.assertEqual(len(seen), len(manifest))


if __name__ == "__main__":
    unittest.main()
