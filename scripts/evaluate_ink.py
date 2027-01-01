"""Compare the deployed recognizer with the pen-adapted one, on identical raw paths."""
import argparse
import hashlib
import json
import zipfile
from pathlib import Path
from xml.etree import ElementTree as ET

import numpy as np
import torch

from evaluate_handwriting import ROOT, board_strokes, distance, notation, samples
from mathassistant.inference import ModelService
from mathassistant.expression import decode

BENCH = ROOT/"data/benchmarks/mathwriting/check160.zip"
FINAL_BENCH = BENCH.with_name("final_round.zip")
OUT = ROOT/"artifacts/evaluation/ink170"


def expressions(split):
    if split == "previous":
        for _, uid, label, xml in samples("final"):
            yield uid, label, board_strokes(xml)
        return
    archive = FINAL_BENCH if split in ("dev","blind") else BENCH
    with zipfile.ZipFile(archive) as z:
        for name in z.namelist():
            if not name.startswith(split+"/") or not name.endswith(".inkml"):
                continue
            ink = ET.fromstring(z.read(name))
            a = {n.get("type"):n.text for n in ink.findall("{*}annotation")}
            if (a["inkCreationMethod"]!="human" or a["splitTagOriginal"]!="train" or
                name!=split+"/"+a["sampleId"]+".inkml"):
                raise ValueError("Unexpected pen sample")
            yield a["sampleId"],a["normalizedLabel"],board_strokes(ink)


def evaluate_lines(service, split, model):
    rows = []
    for uid,target,strokes in expressions(split):
        data = decode(service, dict(pending=strokes,split=True,model=model))
        latex = data["latex"]
        actual, expected = notation(latex),notation(target)
        rows.append(dict(id=uid,target=target,output=latex,exact=expected==actual,
                         edits=distance(expected,actual),raw=[t["raw"] for t in data["tokens"]],
                         chosen=[t["key"] for t in data["tokens"]]))
    expected = {"previous":20,"validation":60,"unseen":100,"dev":60,"blind":100}
    assert len(rows)==len({r["id"] for r in rows})==expected[split]
    return dict(split=split,model=model,n=len(rows),exact=sum(r["exact"] for r in rows),
                edits=sum(r["edits"] for r in rows),rows=rows)


@torch.inference_mode()
def evaluate_symbols(service):
    """Optional original public test set. Never used for model or threshold selection."""
    with np.load(ROOT/"data/processed/math170/dataset.npz") as f:
        x = torch.from_numpy(f["test_images"]).float().unsqueeze(1)/255
        y = torch.from_numpy(f["test_labels"])
    report = {}
    for k in ("cnn","cnn_aug","ink"):
        m = service.loaded[k]
        p = torch.cat([m["model"]((b-m["mean"])/m["std"]) for b in x.split(256)])
        preds = p.argmax(1)
        n = len(service.classes)
        counts = torch.bincount(y*n+preds,minlength=n*n).reshape(n,n)
        f1 = 2*counts.diag()/(counts.sum(0)+counts.sum(1)).clamp(min=1)
        report[k] = dict(n=len(y),correct=int((preds==y).sum()),
                         top3=int((p.topk(3).indices==y[:,None]).any(1).sum()),macro_f1=float(f1.mean()))
    return report


def main():
    arg = argparse.ArgumentParser()
    arg.add_argument("--split",choices=["validation","previous","unseen","dev","blind","final"],default="validation",
                     help="final compares the frozen versions on both development sets, old test and new blind test")
    arg.add_argument("--models",nargs="+",choices=["ensemble","ink_base","ink","ink_split","ink_final","cnn","cnn_aug","mlp"])
    arg.add_argument("--symbols",action="store_true")
    arg.add_argument("--out",type=Path)
    args=arg.parse_args()
    final_round = args.split in ("dev","blind","final") or any(m in ("ink_split","ink_final") for m in args.models or [])
    if args.out is None:
        args.out = OUT.with_name("final170") if final_round else OUT
    if args.models is None:
        args.models = ["ink","ink_split","ink_final"] if final_round else ["ensemble","ink"]
    torch.set_num_threads(min(torch.get_num_threads(), 4))
    service=ModelService(ROOT/"models_math170","math170",include_ink=True)
    assert {"cnn","cnn_aug","ink"}.issubset(service.available),service.unavailable
    args.out.mkdir(parents=True,exist_ok=True)
    fingerprint=hashlib.sha256(service.ink_path.read_bytes()).hexdigest()
    splits = ("validation","dev","unseen","blind") if args.split=="final" else (args.split,)
    for split in splits:
        for m in args.models:
            res=evaluate_lines(service,split,m)
            res["ink_sha256"]=fingerprint
            print(split,m,res["exact"],"/",res["n"],"edits",res["edits"],flush=True)
            (args.out/f"{split}_{m}.json").write_text(json.dumps(res,indent=2,ensure_ascii=False),encoding="utf8")
    if args.symbols:
        score=evaluate_symbols(service)
        print(score)
        (args.out/"symbols.json").write_text(json.dumps(score,indent=2),encoding="utf8")


if __name__ == "__main__":
    main()
