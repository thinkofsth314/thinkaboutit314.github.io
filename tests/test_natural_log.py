"""Handwritten natural-log regression cases on the normal expression path."""
from pathlib import Path
import sys
import unittest

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"src"))
from mathassistant.expression import decode
from mathassistant.inference import ModelService

L=[[88,95],[88,198]]
LOOP=[[91,152],[99,126],[105,102],[102,93],[94,101],[87,122],[84,182],[90,196],[106,192]]
N=[[123,135],[123,196],[124,165],[133,148],[146,139],[156,137],[167,141],[172,153],[173,194]]
X=[[[200,137],[249,195]],[[249,139],[198,195]]]
JOINED=[[93,92],[88,151],[86,191],[91,198],[100,199],[108,193],[112,153],
        [113,137],[113,191],[114,169],[128,145],[143,139],[151,140],[162,148],[164,198]]


@unittest.skipUnless((ROOT/"models_math170/cnn_aug.pt").is_file(),"math170 model required")
class NaturalLogTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.service=ModelService(ROOT/"models_math170","math170")

    def test_spaced_and_cursive(self):
        tight=[[[x-21,y] for x,y in stroke] for stroke in X]
        for strokes in ([L,N]+X,[LOOP,N]+X,[JOINED]+X,[L,N]+tight):
            with self.subTest(strokes=strokes):
                out=decode(self.service,dict(pending=strokes,split=True))
                self.assertEqual(out["latex"],r"\ln x")
                self.assertIn('mathvariant="normal">ln<',out["mathml"])
                self.assertEqual(len(out["tokens"][0]["scores"]),170)

    def test_parentheses(self):
        lp=[[211,113],[199,130],[192,155],[195,183],[211,201]]
        rp=[[305,111],[321,132],[325,160],[321,185],[305,206]]
        strokes=[L,N,lp]+[[[x+36,y] for x,y in p] for p in X]+[rp]
        self.assertEqual(decode(self.service,dict(pending=strokes,split=True))["latex"],r"\ln(x)")

    def test_manual_and_incremental(self):
        items=[]
        for group in ([L],[N],X):
            items=decode(self.service,dict(items=items,pending=group))["tokens"]
        self.assertEqual([t["key"] for t in items],["l","n","x"])
        items[0]["choice"]="1"
        self.assertEqual(decode(self.service,dict(items=items))["latex"],"1nx")
        override=[dict(strokes=[JOINED],choice="ln"),dict(strokes=X)]
        self.assertEqual(decode(self.service,dict(items=override))["latex"],r"\ln x")

    def test_arch_on_same_stem_is_not_ln(self):
        arch=[[125,195],[125,159],[131,145],[143,138],[160,138],[171,144],[176,160],[176,195]]
        for y in (93,135):
            result=decode(self.service,dict(pending=[[[120,y],[120,195]],arch],split=True))
            self.assertEqual(len(result["tokens"]),1)

    def test_numeral_and_plain_variable(self):
        one=[[80,111],[94,94],[94,199]]
        for strokes,tex in (([one,N]+X,"1nx"),([N]+X,"nx"),([N],"n")):
            self.assertEqual(decode(self.service,dict(pending=strokes,split=True))["latex"],tex)


if __name__=="__main__":
    unittest.main()
