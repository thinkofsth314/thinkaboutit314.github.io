"""Extend math90 without changing its train, validation or test samples."""
from collections import Counter, defaultdict
import csv
import hashlib
import io
import json
from pathlib import Path
import random
import sys
import zipfile

import numpy as np
from PIL import Image

from cache_math165 import cache, RAW
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from mathassistant.taxonomy import MATH165, MATH165_ROWS, LATIN
from mathassistant.preprocessing import canonicalize_ink, BlankImageError

OLD = ROOT/"data/processed/math90"
OUT = ROOT/"data/processed/math165"
IDS = {s.key:i for i,s in enumerate(MATH165)}
SPLITS = ("train","val","test")
rng = random.Random(42)
sha = lambda b: hashlib.sha256(b).hexdigest()


def emnist():
    path = RAW/"byclass.zip"
    if sha(path.read_bytes()) != "df24d1cf0eb456624d462a8e4d57d18fe7edade3b32afcbd7e802415c62179fd":
        raise ValueError("Unknown EMNIST archive")
    classes = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz"
    counts = Counter()
    # The ByClass training file is already shuffled. Do not use its official test set.
    with zipfile.ZipFile(path) as z, z.open("emnist-byclass-train.csv") as f:
        for line, raw in enumerate(f,1):
            label, pixels = raw.split(b",",1)
            k = classes[int(label)]
            if k not in LATIN or counts[k] >= (430 if k.islower() else 280):
                continue
            ink = np.fromstring(pixels.decode("ascii"),dtype=np.uint8,sep=",").reshape(28,28).T
            counts[k] += 1
            yield k,"EMNIST",str(line),str(int(label)),sha(raw),ink,None
            if sum(counts.values()) == 430*23+280*26:
                break


def hasy():
    lut = {k:k for k in LATIN if k!="t"}
    lut.update({v:r["key"] for r in MATH165_ROWS for v in r["hasy"].split()})
    archive = RAW.parent/"hasyv2/kaggle.zip"
    if sha(archive.read_bytes())!="67e2571c2d533ed67361935d93cdbe26ceb44b2f22c7d90a88e0074f242219e4":
        raise ValueError("Unknown HASYv2 archive")
    with zipfile.ZipFile(io.BytesIO(archive.read_bytes())) as z:
        def table(path):
            return csv.DictReader(z.read(path).decode("utf8").splitlines())
        test = {Path(r["path"]).name for r in table("classification-task/fold-1/test.csv")}
        for r in table("hasy-data-labels.csv"):
            label = r["latex"]
            if label not in lut:
                continue
            path = r["path"]
            b = z.read(path)
            ink = 255-np.asarray(Image.open(io.BytesIO(b)).convert("L"))
            yield lut[label],"HASYv2",path,label,sha(b),ink,Path(path).name in test


def crohme():
    lut = {r["xai"]:r["key"] for r in MATH165_ROWS if r["xai"]}
    lut.update({k:k for k in "edfijkblpquvw"})
    lut.update(lt="lt",gt="gt")
    seen = set()
    with zipfile.ZipFile(io.BytesIO(cache().read_bytes())) as z:
        for name in z.namelist():
            label = name.split("/")[1]
            raw = z.read(name)
            h = sha(raw)
            if (label,h) in seen:
                continue
            seen.add((label,h))
            ink = 255-np.asarray(Image.open(io.BytesIO(raw)).convert("L"))
            yield lut[label],"CROHME-XaiNano",name,label,h,ink,None


def write_csv(filename,rows):
    with (OUT/filename).open("w",newline="",encoding="utf-8-sig") as f:
        w = csv.DictWriter(f,fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)


def main():
    with (OLD/"manifest.csv").open(encoding="utf-8-sig",newline="") as f:
        manifest = list(csv.DictReader(f))
    known = {r["pixel_sha256"] for r in manifest}
    candidates = {}
    conflicts = set()
    for source in (emnist,hasy,crohme):
        for k,src,path,label,digest,ink,is_test in source():
            try:
                arr = canonicalize_ink(ink.astype(np.float32)/255).preview
            except BlankImageError:
                continue
            h = sha(arr.tobytes())
            if h in known:
                continue
            if h in candidates:
                if candidates[h][0]["label"] != k:
                    conflicts.add(h)
                if not is_test:
                    continue
            idx = IDS[k]
            info = dict(label_index=idx,label=k,display=MATH165[idx].glyph,source=src,
                        source_relpath=path,raw_label=label,sha256=digest,pixel_sha256=h)
            candidates[h] = info,arr,is_test
        print(source.__name__,len(candidates),flush=True)
    pools = defaultdict(list)
    for h,(r,x,test) in candidates.items():
        if h not in conflicts:
            pools[r["label"],r["source"],test].append((r,x))
    extra = defaultdict(list)
    for (k,src,test),pairs in pools.items():
        rng.shuffle(pairs)
        if src=="CROHME-XaiNano":
            pairs=pairs[:(450 if k not in LATIN or k=="e" else 180)]
        if src=="HASYv2":
            cap=90 if k in LATIN else 450
            pairs=pairs[:(cap//10 if test else cap-cap//10)]
        n=len(pairs)
        nt = n if test else (0 if test is False else round(n*.15))
        nv = 0 if test else round(n*.15)
        for i,pair in enumerate(pairs):
            split="test" if i<nt else ("val" if i<nt+nv else "train")
            extra[split].append(pair)
    arrays={}
    with np.load(OLD/"dataset.npz") as d:
        for split in SPLITS:
            xs,ys=d[split+"_images"],d[split+"_labels"]
            more,labels=[],[]
            for i,(r,x) in enumerate(extra[split],len(xs)):
                manifest.append(dict(r,split=split,position=i))
                more.append(x)
                labels.append(r["label_index"])
            arrays[split+"_images"]=np.concatenate([xs,np.stack(more)])
            arrays[split+"_labels"]=np.concatenate([ys,np.asarray(labels,dtype=np.int64)])
            missing=set(IDS.values())-set(arrays[split+"_labels"])
            if missing:
                raise ValueError((split,[MATH165[i].key for i in missing]))
    assert len(manifest)==len({r["pixel_sha256"] for r in manifest})
    assert len(manifest)==len({r["sha256"] for r in manifest})
    OUT.mkdir(parents=True,exist_ok=True)
    np.savez_compressed(OUT/"dataset.npz",**arrays)
    classes=[dict(index=i,label=s.key,display=s.glyph) for i,s in enumerate(MATH165)]
    counts=Counter((r["label"],r["split"]) for r in manifest)
    stats = [dict(c,**{p:counts[c["label"],p] for p in SPLITS},
                  total=sum(counts[c["label"],p] for p in SPLITS)) for c in classes]
    summary=dict(profile="math165",seed=42,classes=len(classes),total=len(manifest),
                 sources=Counter(r["source"] for r in manifest),conflict_groups=len(conflicts),
                 splits={p:len(arrays[p+"_images"]) for p in SPLITS})
    write_csv("manifest.csv",manifest)
    write_csv("class_counts.csv",stats)
    for name,data in [("summary",summary),("class_names",classes)]:
        (OUT/(name+".json")).write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding="utf8")
    print(summary,stats[IDS["e"]])
    print(sorted([(s["total"],s["label"]) for s in stats])[:12])


if __name__=="__main__":
    main()

