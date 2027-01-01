"""Pen geometry, frozen weights and dataset boundaries for the last round."""
from pathlib import Path
import sys
import unittest

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT/"scripts"), str(ROOT/"src")]
from evaluate_handwriting import SPLITS, samples
from evaluate_ink import expressions
from mathassistant.expression import decode
from mathassistant.inference import ModelService
from mathassistant.pen_refine import refine_groups
from prepare_ink import RAW


def fixed(classes, scores):
    def predict(groups):
        if len(groups)!=len(scores):
            raise AssertionError("Unexpected number of segmentation candidates")
        return np.array([[v if name==k else 0 for name in classes] for k,v in scores])
    return predict


class FinalPenTest(unittest.TestCase):
    def test_merge_parallel_bars_and_keep_separated_minuses(self):
        bars=[[[[10,102],[54,103]]],[[[12,125],[55,125]]]]
        keys=["minus","equal"]
        predict=fixed(keys,[("minus",.9),("minus",.95),("equal",.96)])
        self.assertEqual(refine_groups(bars,predict,keys,36),[bars[0]+bars[1]])
        bars[1]=[[[160,125],[205,125]]]
        self.assertEqual(refine_groups(bars,None,keys,36),bars)

    def test_clear_digits_are_not_a_letter(self):
        pair=[[[[25,95],[25,175]]],[[[40,95],[33,156],[65,156],[65,95],[65,175]]]]
        keys=["1","4","M"]
        predict=fixed(keys,[("1",.99),("4",.98),("M",.93)])
        self.assertEqual(refine_groups(pair,predict,keys,36),pair)

    def test_split_script_under_capacity_only(self):
        g=[[[20,127],[87,202]],[[75,70],[121,104]]]
        keys=["psi","a","2"]
        predict=fixed(keys,[("psi",.38),("a",.94),("2",.98)])
        self.assertEqual(refine_groups([g],predict,keys,2),[[g[0]],[g[1]]])
        self.assertEqual(refine_groups([g],predict,keys,1),[g])

    def test_no_old_benchmark_reuse(self):
        old={u:l for s in SPLITS for _,u,l,_ in samples(s)}
        old.update({u:l for s in ("validation","unseen") for u,l,_ in expressions(s)})
        new={}
        for s,n in [("dev",60),("blind",100)]:
            rows=list(expressions(s))
            self.assertEqual(len(rows),n)
            new.update({u:l for u,l,_ in rows})
        self.assertEqual(len(new),160)
        self.assertEqual(len(set(new.values())),160)
        self.assertTrue(set(old).isdisjoint(new))
        self.assertTrue(set(old.values()).isdisjoint(new.values()))
        if (RAW/"lines.json").exists() and (RAW/"symbols.jsonl").exists():
            from prepare_final import exclude
            ids,labels=exclude()
            self.assertTrue(ids.isdisjoint(new))
            self.assertTrue(labels.isdisjoint(new.values()))

    @unittest.skipUnless((ROOT/"models_math170_ink/cnn.pt").exists(),"Pen weights required")
    def test_real_dev_strokes(self):
        svc=ModelService(ROOT/"models_math170","math170",include_ink=True)
        cases={"3n^{2}","j<k","i<k-1","a^{2}+b^{4}","2m_{e}c^{2}","R_{e}<1"}
        for s in ("validation","dev"):
            for _,target,strokes in expressions(s):
                if target not in cases:
                    continue
                data=decode(svc,dict(pending=strokes,split=True,model="ink_final"))
                self.assertEqual(data["latex"],target)
                cases.remove(target)
        self.assertFalse(cases)


if __name__=="__main__":
    unittest.main()
