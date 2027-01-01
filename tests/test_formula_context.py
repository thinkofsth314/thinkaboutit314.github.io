"""Regressions with controlled scores. These are rule checks, not accuracy data."""
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from mathassistant.expression import recognize_boxes, separate
from mathassistant.taxonomy import MATH170


KEYS = [s.key for s in MATH170]
AMBIGUOUS = {"lt": .46, "x": .39, "angle": .15}
CROSS = [[[5, 100], [73, 184]], [[74, 102], [6, 185]]]


def predict(*values, edits=None, raised=None, strokes=None, model="ensemble"):
    probabilities = np.zeros((len(values), len(KEYS)), dtype=np.float32)
    boxes, items = [], []
    for i, v in enumerate(values):
        for key, p in ({v: 1.} if isinstance(v, str) else v).items():
            probabilities[i, KEYS.index(key)] = p
        y, h = (42, 56) if i == raised else (100, 95)
        boxes.append([50+100*i, y, 120+100*i, y+h])
        items.append({"strokes": (strokes or {}).get(i, []), **(edits or {}).get(i, {})})
    with patch("mathassistant.expression.classify", return_value=probabilities):
        return recognize_boxes(SimpleNamespace(classes=MATH170), [], boxes, items, model=model)


class ContextTests(unittest.TestCase):
    def test_final_reranking_and_manual_choice(self):
        tall = {"K":.66,"k":.29,"kappa":.05}
        inputs = ("j","lt",tall)
        d = predict(*inputs,model="ink_final")
        self.assertEqual(d["latex"], "j<k")
        self.assertEqual(d["tokens"][-1]["raw"],"K")
        self.assertAlmostEqual(d["tokens"][-1]["scores"]["K"],.66)
        self.assertEqual(predict(*inputs,model="ink_final",edits={2:{"choice":"K"}})["latex"],"j<K")
        self.assertEqual(predict("j","lt",{"K":.99,"k":.01},model="ink_final")["latex"],"j<K")

    def test_final_bars_and_inequalities(self):
        bar = {"vbar":.77,"1":.21,"l":.02}
        for parts,expected in [
            (("0","lt",bar),"0<1"), ((bar,"x",bar),"|x|"),
            (("t","equal",bar,bar,"9"),"t=119"),
            (("l","n",AMBIGUOUS),r"\ln x"),
            (("x",AMBIGUOUS,"2"),"x<2"),
            (("2","times","plus","1"),"2x+1"),
            (("2","times","3"),r"2\times3"),
            (("O","lparen","n","rparen"),"O(n)"),
        ]:
            self.assertEqual(predict(*parts,model="ink_final")["latex"],expected)
        self.assertEqual(predict("3","n",model="ink_final",edits={1:{"role":"sub"}})["latex"],"3_{n}")

    def test_pen_function_confusions_need_an_operand_and_visual_support(self):
        for a, b, mistaken, intended in [("s","n","1","i"), ("c","s","0","o"), ("l","g","0","o")]:
            middle = {mistaken:.75, intended:.25}
            parts = (a, middle, b)
            name = a+intended+b
            result = predict(*parts,"x",model="ink")
            self.assertEqual(result["latex"], "\\"+name+" x")
            self.assertEqual(result["tokens"][1]["raw"], mistaken)
            self.assertEqual(predict(*parts,model="ink")["tokens"][1]["key"], mistaken)
            self.assertEqual(predict(a,mistaken,b,"x",model="ink")["tokens"][1]["key"], mistaken)
            fixed = predict(*parts,"x",model="ink",edits={1:{"choice":mistaken}})
            self.assertEqual(fixed["tokens"][1]["key"], mistaken)

    def test_pen_context_respects_inequality_and_manual_layout(self):
        self.assertEqual(predict("l","n",AMBIGUOUS,model="ink")["latex"], r"\ln x")
        self.assertEqual(predict("x",AMBIGUOUS,"2",model="ink")["latex"], "x<2")
        self.assertEqual(predict("2","times","plus","1",model="ink")["latex"], "2x+1")
        self.assertEqual(predict("1",{"O":.65,"0":.35},model="ink")["latex"], "10")
        self.assertEqual(predict("a","equal","b",raised=1,model="ink")["latex"], "a=b")
        t = predict("x","2",model="ink",edits={1:{"role":"sub"}})
        self.assertEqual(t["latex"], "x_{2}")

    def test_log_preserves_scores_and_exponent(self):
        result = predict("l", "n", AMBIGUOUS, "2", raised=3)
        self.assertEqual(result["latex"], r"\ln x^{2}")
        token = result["tokens"][2]
        self.assertEqual((token["raw"], token["key"], token["context"]), ("lt", "x", "argument"))
        self.assertEqual(token["top"], ["lt", "x", "angle"])
        self.assertAlmostEqual(token["scores"]["lt"], .46)

    def test_function_names_and_real_inequalities(self):
        for prefix in [("s", "i", "n"), ("sin",), ("log",), ("cos",), ("tan",)]:
            self.assertEqual(predict(*prefix, AMBIGUOUS)["tokens"][-1]["key"], "x")
        self.assertEqual(predict("x", AMBIGUOUS, "2")["latex"], "x<2")
        self.assertEqual(predict("l","n","x",AMBIGUOUS,"2")["latex"], r"\ln x<2")
        self.assertEqual(predict("l","n","2")["latex"], r"\ln2")
        self.assertEqual(predict("l","n","lparen","x","rparen")["latex"], r"\ln(x)")

    def test_no_forced_argument(self):
        for p in [{"lt": .91, "x": .09}, {"lt": .31, "angle": .30, "gt": .21, "x": .18}]:
            self.assertEqual(predict("l", "n", p)["tokens"][-1]["key"], "lt")
        edited = predict("l", "n", AMBIGUOUS, edits={2: {"choice": "lt"}})
        self.assertEqual(edited["latex"], r"\ln<")
        self.assertNotIn("context", edited["tokens"][2])
        self.assertEqual(predict("l","n",AMBIGUOUS,edits={1: {"role":"sup"}})["latex"], "l^{n}<")

    def test_cross_or_product(self):
        self.assertEqual(predict("2", "times", "plus", "1")["latex"], "2x+1")
        self.assertEqual(predict("2", "times", "3")["latex"], r"2\times3")
        self.assertEqual(predict("2", "x", "3", strokes={1: CROSS})["latex"], r"2\times3")
        self.assertEqual(predict("2", "x", "3", strokes={1: CROSS}, raised=2)["latex"], "2x^{3}")
        self.assertEqual(predict("2", "x", "3", strokes={1: CROSS},
                                 edits={1: {"choice":"x"}})["latex"], "2x3")
        self.assertEqual(predict("2", "x", "plus", "1",
                                 edits={1: {"choice":"times"}})["latex"], r"2\times+1")

    def test_bar_and_operands(self):
        bar = {"vbar": .72, "1": .23, "l": .05}
        self.assertEqual(predict("x", "equal", "minus", bar)["latex"], "x=-1")
        self.assertEqual(predict("x", "equal", bar, "y", bar)["latex"], "x=|y|")
        self.assertEqual(predict("x", "equal", bar, edits={2:{"choice":"vbar"}})["latex"], "x=|")

    def test_edge_overlap_is_not_a_join(self):
        self.assertEqual(len(separate([[[100,105],[149,196]],[[145,88],[187,123]]])),2)
        self.assertEqual(len(separate(CROSS)),1)
        self.assertEqual(len(separate([[[150,95],[150,202]],[[155,200],[165,140],[199,190]]])),1)


if __name__ == "__main__":
    unittest.main()
