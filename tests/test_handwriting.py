"""Protect the evaluation protocol and two multi-stroke regressions."""
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from evaluate_handwriting import SPLITS, board_strokes, notation, samples
from mathassistant.expression import decode
from mathassistant.inference import ModelService


class HandwritingTests(unittest.TestCase):
    def test_disjoint_ink_and_correct_split(self):
        seen_ids, seen_labels = set(), set()
        for split in SPLITS:
            records = samples(split)
            self.assertEqual(len(records), 20)
            for _, uid, label, ink in records:
                self.assertNotIn(uid, seen_ids)
                self.assertNotIn(label, seen_labels)
                seen_ids.add(uid)
                seen_labels.add(label)
                paths = board_strokes(ink)
                self.assertEqual(len(paths), len(ink.findall("{*}trace")))
                self.assertTrue(all(0 <= x < 1100 and 0 <= y < 300 for line in paths for x,y in line))

    def test_scoring(self):
        self.assertEqual(notation("ln x"), notation(r"\ln x"))
        self.assertNotEqual(notation("x<2"), notation("x>2"))
        self.assertNotEqual(notation("x^{2}"), notation("x_{2}"))
        self.assertNotEqual(notation("C"), notation("c"))
        self.assertNotEqual(notation(r"\chi"), notation("x"))

    @unittest.skipUnless((ROOT/"models_math170/cnn_aug.pt").exists(), "math170 weights needed")
    def test_multistroke_regressions(self):
        service = ModelService(ROOT/"models_math170", "math170")
        records = {label:ink for _, _, label, ink in samples("holdout")}
        for label in ("H=0.40", "cos^{2}z"):
            with self.subTest(label=label):
                result = decode(service, {"pending":board_strokes(records[label]), "split":True})
                self.assertEqual(notation(result["latex"]), notation(label))


if __name__ == "__main__":
    unittest.main()
