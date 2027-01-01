from pathlib import Path
import sys
import unittest
import numpy as np
import torch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"src"))
from mathassistant.expression import render
from mathassistant.inference import ModelService
from mathassistant.taxonomy import keys_for, model_directory


class Math170Tests(unittest.TestCase):
    def test_labels_and_rendering(self):
        keys = keys_for("math170")
        self.assertEqual(keys[:165],keys_for("math165"))
        self.assertEqual(keys[165:],["nexists","mp","cong","ni","nsubseteq"])
        for k in keys[165:]:
            self.assertEqual(render([dict(key=k,position="base")])[0],"\\"+k)

    @unittest.skipUnless((ROOT/"data/processed/math170/dataset.npz").exists(),"Missing dataset")
    def test_data(self):
        seen = set()
        with np.load(ROOT/"data/processed/math165/dataset.npz") as old, \
             np.load(ROOT/"data/processed/math170/dataset.npz") as new:
            for part in ("train","val","test"):
                for suffix in ("images","labels"):
                    k=part+"_"+suffix
                    prev=old[k]
                    np.testing.assert_array_equal(prev,new[k][:len(prev)])
                xs,ys=new[part+"_images"],new[part+"_labels"]
                self.assertEqual(set(ys),set(range(170)))
                self.assertEqual(xs.shape,(len(ys),28,28))
                for x in xs:
                    self.assertNotIn(x.tobytes(),seen)
                    seen.add(x.tobytes())

    @unittest.skipUnless((ROOT/"models_math170/cnn_aug.pt").exists(),"Missing checkpoints")
    def test_preserved_parameters(self):
        old=ModelService(model_directory(ROOT,"math165"),"math165")
        new=ModelService(model_directory(ROOT,"math170"),"math170")
        self.assertEqual(set(new.available),{"mlp","cnn","cnn_aug"})
        for name in new.available:
            state=new.loaded[name]["model"].state_dict()
            for k,src in old.loaded[name]["model"].state_dict().items():
                dst=state[k]
                if src.shape!=dst.shape:
                    self.assertEqual(dst.size(0),170)
                    dst=dst[:165]
                self.assertTrue(torch.equal(dst,src))


if __name__=="__main__":
    unittest.main()
