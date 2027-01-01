import csv
import hashlib
from pathlib import Path
import string
import sys
import unittest
import xml.etree.ElementTree as ET

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from mathassistant.expression import render, decode, TEX
from mathassistant.taxonomy import keys_for, model_directory
from mathassistant.inference import ModelService

DATA = ROOT / "data/processed"
MODELS = model_directory(ROOT, "math165")


class ExpandedSymbolTests(unittest.TestCase):
    def test_append_only(self):
        keys = keys_for("math165")
        self.assertEqual(keys[:90],keys_for("math90"))
        self.assertEqual(len(set(keys)),165)
        self.assertTrue(set(string.ascii_letters).issubset(keys))
        self.assertTrue(set(keys).issubset(TEX))

    def test_latex(self):
        for pattern, expected in [
            ("e ^x","e^{x}"), ("e ^2 ^x","e^{2x}"),
            ("e ^i ^pi plus 1 equal 0",r"e^{i\pi}+1=0"),
            ("f lparen x rparen equal s i n x",r"f(x)=\sin x"),
            ("c o s lparen x rparen",r"\cos(x)"),
            ("l n x plus log _2 x",r"\ln x+\log_{2}x"),
            ("l i m _x _to _0",r"\lim_{x\rightarrow0}"),
            ("a x ^2 plus b x plus c","ax^{2}+bx+c"),
            ("A B equal C","AB=C"),("n factorial","n!"),
            ("lbrace x comma y rbrace",r"\{x,y\}"),
            ("f prime lparen x rparen","f'(x)"),
            ("integral x d x", r"\int xdx"),
            ("lbrack 0 comma 1 rbrack","[0,1]"),
        ]:
            with self.subTest(pattern=pattern):
                tokens = [dict(key=w.lstrip("^_"),position={"^":"sup","_":"sub"}.get(w[0],"base"))
                          for w in pattern.split()]
                latex,mathml=render(tokens)
                ET.fromstring(mathml)
                self.assertEqual(latex,expected)

    @unittest.skipUnless((DATA/"math165/dataset.npz").is_file(),"math165 data required")
    def test_split_integrity(self):
        seen = set()
        with np.load(DATA/"math165/dataset.npz") as d, np.load(DATA/"math90/dataset.npz") as old:
            with (DATA/"math165/manifest.csv").open(encoding="utf-8-sig") as f:
                records=list(csv.DictReader(f))
            keys=keys_for("math165")
            for split in ("train","val","test"):
                x,y = d[split+"_images"],d[split+"_labels"]
                for part in ("_images","_labels"):
                    baseline=old[split+part]
                    np.testing.assert_array_equal(d[split+part][:len(baseline)],baseline)
                self.assertEqual(set(y),set(range(165)))
                self.assertEqual(x.shape,(len(y),28,28))
                self.assertTrue((x.max(axis=(1,2))>0).all())
                rows = [r for r in records if r["split"]==split]
                for i,(img,lab,r) in enumerate(zip(x,y,rows,strict=True)):
                    digest=hashlib.sha256(img.tobytes()).hexdigest()
                    self.assertNotIn(digest,seen)
                    seen.add(digest)
                    self.assertEqual(r["pixel_sha256"],digest)
                    self.assertEqual(int(r["position"]),i)
                    self.assertEqual(r["label"],keys[lab])
            self.assertEqual(len(seen),len(records))

    @unittest.skipUnless(all((MODELS/f"{k}.pt").exists() for k in ("mlp","cnn","cnn_aug")),
                         "math165 checkpoints required")
    def test_predict(self):
        service=ModelService(MODELS,"math165")
        self.assertFalse(service.unavailable)
        self.assertEqual(len(service.available),3)
        for strokes in [[[[173,157],[191,155],[215,150],[234,141],[244,129],[243,118],[232,108],[218,105],[201,109],[185,123],[176,140],[175,161],[181,176],[195,189],[214,194],[235,190],[250,181]],[[277,47],[319,101]],[[320,44],[276,98]]], [[[173,157],[191,155],[215,150],[234,141],[244,129],[243,118],[232,108],[218,105],[201,109],[185,123],[176,140],[175,161],[181,176],[195,189],[214,194],[235,190],[250,181]],[[272,53],[278,45],[287,41],[298,41],[306,46],[308,53],[306,60],[299,69],[272,96],[311,96]],[[333,47],[375,101]],[[376,44],[332,98]]]]:
            result=decode(service,dict(pending=strokes,split=True))
            self.assertEqual(len(result["tokens"]),len(strokes)-1)
            for token in result["tokens"]:
                self.assertEqual(len(token["scores"]),165)
                self.assertAlmostEqual(sum(token["scores"].values()),1,places=5)
            ET.fromstring(result["mathml"])


if __name__=="__main__":
    unittest.main()
