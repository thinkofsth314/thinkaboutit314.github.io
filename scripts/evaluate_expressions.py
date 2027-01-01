"""Diagnostic using held-out single-symbol validation images in synthetic layouts.

Given boxes, so this tests recognition and attachment, not the stroke splitter.
Never report this number as accuracy on real handwritten formulas.
"""
import argparse
import csv
import json
from pathlib import Path
import sys

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from mathassistant.expression import recognize_boxes
from mathassistant.inference import ModelService

# Ground truth is declared separately from the renderer.
CASES = [
    ("2 x plus 3 equal 5", "2x+3=5"),
    ("x ^2 plus 2 x plus 1", "x^{2}+2x+1"),
    ("3 x ^2 minus 5 y equal 7", "3x^{2}-5y=7"),
    ("pi x ^2", r"\pi x^{2}"),
    ("x _1 plus y _2", "x_{1}+y_{2}"),
    ("alpha x ^2 plus beta x plus 1", r"\alpha x^{2}+\beta x+1"),
    ("x _1 ^2 plus 3", "x_{1}^{2}+3"),
    ("2 times 3 equal 6", r"2\times3=6"),
    ("x in reals", r"x\in\mathbb{R}"),
    ("x ^1 ^2 minus 1", "x^{12}-1"),
]


EXTENDED = [
    ("e ^x", "e^{x}"),
    ("e ^2 ^x", "e^{2x}"),
    ("e ^i ^pi plus 1 equal 0", r"e^{i\pi}+1=0"),
    ("f lparen x rparen", "f(x)"),
    ("a x ^2 plus b x plus c", "ax^{2}+bx+c"),
    ("integral x d x", r"\int xdx"),
    ("sin x", r"\sin x"),
    ("cos x", r"\cos x"),
    ("log _2 x", r"\log_{2}x"),
    ("x _n", "x_{n}"),
]


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--profile",choices=("math90","math165","math170"),default="math90")
    profile=parser.parse_args().profile
    rng = np.random.default_rng(137)
    service = ModelService(ROOT/("models_"+profile), profile)
    assert {"cnn","cnn_aug"}.issubset(service.available)
    with np.load(ROOT/"data/processed"/profile/"dataset.npz") as d:
        x,y = d["val_images"], d["val_labels"]
    pools = {s.key: rng.permutation(np.flatnonzero(y==i)).tolist() for i,s in enumerate(service.classes)}
    templates, details = [], []
    for pattern, expected in (CASES + EXTENDED if profile!="math90" else CASES):
        for trial in range(10):
            imgs, boxes, truth, ids = [], [], [], []
            cursor = 35
            for descriptor in pattern.split():
                role = {"^":"sup","_":"sub"}.get(descriptor[0],"base")
                key = descriptor.lstrip("_^")
                if not pools[key]:
                    pools[key]=rng.permutation(np.flatnonzero(y==service.key_to_index[key])).tolist()
                idx = pools[key].pop()
                im = x[idx]
                sy,sx = np.where(im>32)
                w = int(sx.max()-sx.min()+1)
                h = int(sy.max()-sy.min()+1)
                size = rng.uniform(85,112) if role=="base" else rng.uniform(43,64)
                scale = size/max(w,h)
                center = {"base":150,"sup":85,"sub":215}[role]+rng.normal(0,6)
                box = [cursor,round(center-scale*h/2),cursor+round(scale*w),round(center+scale*h/2)]
                cursor=box[2]+int(rng.integers(12,26))
                imgs.append(im.astype(np.float32)/255)
                ids.append(str(idx))
                boxes.append(box)
                truth.append((key,role))
            result=recognize_boxes(service,imgs,boxes,[{"strokes":[]} for _ in boxes])
            predicted=[(t["key"],t["position"]) for t in result["tokens"]]
            details.append(dict(template=expected,trial=trial+1,output=result["latex"],
                        exact=int(expected==result["latex"]),symbols=len(truth),
                        key_hits=sum(a==b for (a,_),(b,_) in zip(truth,predicted)),
                        role_hits=sum(a==b for (_,a),(_,b) in zip(truth,predicted)),val_indices=" ".join(ids)))
        templates.append((expected,sum(row["exact"] for row in details[-10:])))
    folder=ROOT/"artifacts/evaluation"/("expressions"+profile[4:] if profile!="math90" else "expressions")
    folder.mkdir(exist_ok=True,parents=True)
    with (folder/"validation.csv").open("w",encoding="utf-8-sig",newline="") as f:
        writer=csv.DictWriter(f,fieldnames=list(details[0]))
        writer.writeheader()
        writer.writerows(details)
    report=dict(source=profile+" validation images; synthetic geometry; known boxes",
                samples=len(details),by_template=dict(templates),
                **{k:sum(r[k] for r in details) for k in ("symbols","key_hits","role_hits","exact")})
    (folder/"summary.json").write_text(json.dumps(report,indent=2),encoding="utf8")
    print(report)


if __name__=="__main__":
    main()

