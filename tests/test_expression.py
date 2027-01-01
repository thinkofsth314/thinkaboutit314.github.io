import sys
import unittest
from pathlib import Path
from xml.etree import ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from mathassistant.expression import TEX, decode, render, separate
from mathassistant.inference import ModelService
from mathassistant.relation import placement
from mathassistant.taxonomy import keys_for

X = [[[82, 108], [146, 195]], [[141, 109], [82, 198]]]
ONE = [[[175, 221], [190, 207], [192, 260]]]
PLUS = [[[247, 150], [320, 150]], [[283, 118], [283, 181]]]
TWO = [[[375, 125], [390, 105], [416, 105], [431, 124], [423, 145], [373, 196], [442, 195]]]
EQUAL = [[[490, 136], [563, 136]], [[488, 165], [561, 166]]]
LAST = [[[604, 119], [627, 100], [628, 198]]]


class LayoutTests(unittest.TestCase):
    def test_layout(self):
        anchor = [100, 100, 170, 200]
        for expected, y, height in (("sup", 64, 58), ("sub", 185, 54), ("base", 92, 110)):
            role, p = placement(anchor, [190, y, 232, y+height])
            self.assertEqual(expected, role)
            self.assertAlmostEqual(sum(p), 1)

    def test_group_pen_strokes(self):
        groups = separate(EQUAL + PLUS + X + TWO)
        self.assertEqual([len(g) for g in groups], [2, 2, 1, 2])
        self.assertEqual(len(separate([[[100, 120]], [[73, 150], [126, 150]], [[99, 184]]])), 1)

    def test_mathml_and_tex(self):
        latex, mathml = render([dict(key=k, position=r) for k, r in
            [("pi","base"), ("x","base"), ("2","sup"), ("1","sub"), ("0","sup"),
             ("lt","base"), ("alpha","base")]])
        self.assertEqual(latex, r"\pi x_{1}^{20}<\alpha")
        self.assertIn("<msubsup>", mathml)
        ET.fromstring(mathml)
        with self.assertRaises(ValueError):
            render([dict(key="1", position="sup")])

    def test_all_symbols(self):
        self.assertEqual(set(TEX), set(keys_for("math170")))
        for k in keys_for("math170"):
            tex, mathml = render([dict(key=k, position="base")])
            self.assertTrue(tex)
            ET.fromstring(mathml)


@unittest.skipUnless(all((ROOT/f"models_math90/{name}.pt").is_file()
                         for name in ("cnn", "cnn_aug")), "math90 CNN weights required")
class FormulaTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.service = ModelService(ROOT/"models_math90", "math90")

    def test_whole_line(self):
        strokes = X + ONE + PLUS + TWO + EQUAL + LAST
        result = decode(self.service, {"pending": strokes, "split": True})
        self.assertEqual(result["latex"], "x_{1}+2=1")
        self.assertEqual(len(result["tokens"]), 6)
        for token in result["tokens"]:
            self.assertEqual(len(token["scores"]), 90)
            self.assertAlmostEqual(sum(token["scores"].values()), 1, places=5)
            self.assertEqual(len(token["top"]), 3)

    def test_stepwise_and_correction(self):
        r = decode(self.service, {"pending": X})
        r = decode(self.service, {"items": r["tokens"], "pending": ONE})
        self.assertEqual(r["latex"], "x_{1}")
        second = r["tokens"][1]
        second.update(choice="2", role="sup")
        r = decode(self.service, {"items": r["tokens"], "model": "cnn"})
        self.assertEqual(r["latex"], "x^{2}")
        self.assertEqual(decode(self.service, {"items":[second]})["latex"], "2")
        self.assertEqual(decode(self.service, {})["tokens"], [])

    def test_bad_payload(self):
        for req in ({"pending":[[]]}, {"pending":[[[1100,50]]]},
                    {"items":[{"strokes":X, "choice":"<script>"}]},
                    {"items":[{"strokes":X}]*37}, {"pending":X, "model":"missing"}):
            with self.assertRaises(ValueError):
                decode(self.service, req)


if __name__ == "__main__":
    unittest.main()
