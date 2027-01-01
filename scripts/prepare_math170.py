"""Append five HASYv2 labels to math165, keeping old splits byte-for-byte."""
import csv
import hashlib
import io
import json
import random
import zipfile
from collections import defaultdict, Counter
from pathlib import Path
import sys

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from mathassistant.taxonomy import MATH170, EXTRA5
from mathassistant.preprocessing import canonicalize_ink
from prepare_math90 import ARCHIVE, check_archive

BASE = ROOT/"data/processed/math165"
OUT = ROOT/"data/processed/math170"
SPLITS = ("train", "val", "test")


def sha(data):
    return hashlib.sha256(data).hexdigest()


def new_samples(existing):
    lookup = {"\\"+s.key: i for i,s in enumerate(MATH170) if s in EXTRA5}
    samples = {}
    conflicts = set()
    check_archive(False)
    with zipfile.ZipFile(io.BytesIO(ARCHIVE.read_bytes())) as z:
        def table(name):
            return csv.DictReader(z.read(name).decode("utf-8-sig").splitlines())
        test = {Path(r["path"]).name for r in table("classification-task/fold-1/test.csv")}
        for row in table("hasy-data-labels.csv"):
            label = row["latex"]
            if label not in lookup:
                continue
            i = lookup[label]
            path = row["path"]
            b = z.read(path)
            image = Image.open(io.BytesIO(b)).convert("L")
            ink = (255 - np.asarray(image, dtype=np.float32)) / 255
            x = canonicalize_ink(ink).preview
            h = sha(x.tobytes())
            if h in existing:
                continue
            is_test = Path(path).name in test
            if h in samples:
                if samples[h][0]["label_index"] != i:
                    conflicts.add(h)
                if not is_test:
                    continue
            s = MATH170[i]
            info = dict(label_index=i, label=s.key, display=s.glyph, source="HASYv2",
                        source_relpath=path, raw_label=label, sha256=sha(b), pixel_sha256=h)
            samples[h] = (info,x,is_test)
    pools = defaultdict(list)
    for h,(r,x,is_test) in samples.items():
        if h not in conflicts:
            pools[r["label"],is_test].append((r,x))
    rng = random.Random(42)
    for s in EXTRA5:
        for test_part, limit in ((False,450),(True,50)):
            pool = pools[s.key,test_part]
            rng.shuffle(pool)
            nval = round(min(limit,len(pool))/6)
            for j,(info,x) in enumerate(pool[:limit]):
                split = "test" if test_part else "val" if j<nval else "train"
                yield split,info,x


def main():
    with (BASE/"manifest.csv").open(encoding="utf-8-sig",newline="") as f:
        rows = list(csv.DictReader(f))
    pending = defaultdict(list)
    for split,info,x in new_samples({r["pixel_sha256"] for r in rows}):
        pending[split].append((info,x))
    arrays = {}
    with np.load(BASE/"dataset.npz") as d:
        for split in SPLITS:
            x, y = d[split+"_images"], d[split+"_labels"]
            for pos,(r,_) in enumerate(pending[split],len(y)):
                rows.append(dict(r,split=split,position=pos))
            xs = np.stack([im for _,im in pending[split]])
            ys = np.asarray([r["label_index"] for r,_ in pending[split]], dtype=np.int64)
            arrays[split+"_images"] = np.concatenate([x,xs])
            arrays[split+"_labels"] = np.concatenate([y,ys])
            assert set(arrays[split+"_labels"])==set(range(170))
    for key in ("sha256","pixel_sha256"):
        assert len({r[key] for r in rows})==len(rows)
    counts = Counter((r["label"],r["split"]) for r in rows)
    classes = [dict(index=i,label=s.key,display=s.glyph) for i,s in enumerate(MATH170)]
    stats = []
    for c in classes:
        nums = {p:counts[c["label"],p] for p in SPLITS}
        stats.append(dict(c,**nums,total=sum(nums.values())))
    summary = dict(profile="math170",classes=170,seed=42,total=len(rows),
                   splits={p:len(arrays[p+"_images"]) for p in SPLITS},
                   new=stats[-5:])
    OUT.mkdir(parents=True,exist_ok=True)
    np.savez_compressed(OUT/"dataset.npz",**arrays)
    for name,contents in (("manifest",rows),("class_counts",stats)):
        with (OUT/(name+".csv")).open("w",newline="",encoding="utf-8-sig") as f:
            writer=csv.DictWriter(f, fieldnames=list(contents[0]))
            writer.writeheader()
            writer.writerows(contents)
    for name,obj in (("class_names",classes),("summary",summary)):
        (OUT/(name+".json")).write_text(json.dumps(obj,ensure_ascii=False,indent=2),encoding="utf8")
    print(summary)


if __name__=="__main__":
    main()
