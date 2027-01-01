"""Prepare real pen data for MathScribe. No expression benchmark labels enter inference."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import random
import re
import tarfile
import xml.etree.ElementTree as ET
import zipfile

import numpy as np

from evaluate_handwriting import ARCHIVE, ROOT, board_strokes
from mathassistant.expression import TEX, raster, bounds, separate
from mathassistant.taxonomy import keys_for

RAW = ROOT / "data/raw/mathwriting"
OUT = ROOT / "data/processed/ink170"
BENCH = ROOT / "data/benchmarks/mathwriting"
PREFIX_SHA = "b2fa34e893e8c621bd89153bb5766db75dbea84f4f4f49be1467bd35ec7be2a7"
KEYS = keys_for("math170")
MAP = {tex: k for k, tex in TEX.items()}
MAP.update({r"\sqrt":"sqrt", r"\prime":"prime", r"\le":"leq", r"\ge":"geq",
            r"\ne":"neq", r"\vartheta":"theta", r"\varphi":"phi", r"\varepsilon":"epsilon",
            r"\to":"to", r"\backslash":"setminus", r"\|":"parallel"})


def meta(ink):
    return {a.get("type"):a.text for a in ink.findall("{*}annotation")}


def cache(prefix):
    """Stream the first 176 MiB of the official 2024 tgz. Accept only this verified prefix."""
    with prefix.open("rb") as f:
        if hashlib.file_digest(f, "sha256").hexdigest() != PREFIX_SHA:
            raise ValueError("Expected bytes 0-184549375 of mathwriting-2024.tgz")
    RAW.mkdir(exist_ok=True, parents=True)
    with zipfile.ZipFile(ARCHIVE) as z:
        old = {Path(n).stem for n in z.namelist() if n.endswith(".inkml")}
    labels = {}
    with tarfile.open(prefix, "r|gz", bufsize=262144) as t, \
            zipfile.ZipFile(RAW/"symbols.zip","w",zipfile.ZIP_DEFLATED) as symbols, \
            zipfile.ZipFile(RAW/"lines.zip","w") as lines:
        try:
            for entry in t:
                if entry.name.endswith("/symbols.jsonl"):
                    data = t.extractfile(entry).read()
                    (RAW/"symbols.jsonl").write_bytes(data)
                    parents = {json.loads(s)["sourceSampleId"] for s in data.splitlines()}
                    assert not old & parents
                    reserved = parents | old
                if not entry.name.endswith(".inkml"):
                    continue
                data = t.extractfile(entry).read()
                a = meta(ET.fromstring(data))
                uid = a["sampleId"]
                if a["inkCreationMethod"] != "human":
                    continue
                if a["splitTagOriginal"] == "symbols":
                    symbols.writestr(uid+".inkml", data)
                elif (a["splitTagOriginal"] == "train" and uid not in reserved
                      and len(a["normalizedLabel"]) < 85):
                    labels[uid] = a["normalizedLabel"]
                    lines.writestr(uid+".inkml", data)
        except (EOFError, tarfile.ReadError):
            # Prefix terminates in the middle of an entry. Never use its partial contents.
            pass
        if len(labels)!=32469 or len(symbols.namelist())!=6423:
            raise ValueError("Incomplete MathWriting cache")
    (RAW/"lines.json").write_text(json.dumps(labels), encoding="utf8")


def is_short(s):
    visible = re.sub(r"[{}^_]", "", s)
    return (re.fullmatch(r"(?:[A-Za-z0-9+<>=()./-]|[_^]\{[A-Za-z0-9]\})+", s)
            and 3 <= len(visible) <= 6 and re.search(r"[()^_=<>+-]", s)
            and s.count("(") == s.count(")") and re.search(r"[A-Za-z0-9)]$", visible)
            and len(re.findall("[a-zA-Z0-9]", s)) >= 2)


def target_keys(label):
    """Limit automatic alignment to linear expressions with non-nested scripts."""
    if re.search(r"\{[^{}]*\{|\\(?:frac|sqrt|over|hat|vec|begin|end|dot|tilde)",label):
        return []
    parts = re.findall(r"\\[A-Za-z]+|\\.|[^\s{}^_]", label)
    if not 2 <= len(parts) <= 18 or not all(p in MAP for p in parts):
        return []
    return [MAP[p] for p in parts]


def fixed_sets(lines, labels, excluded, parents):
    """Reserve whole label families, not just IDs, before extracting any training glyph."""
    pool = {}
    for uid, label in sorted(labels.items()):
        if label not in excluded and uid not in parents and is_short(label):
            pool.setdefault(label,uid)
    picks = random.Random(209).sample(sorted(pool.values()),160)
    with zipfile.ZipFile(BENCH/"check160.zip","w",zipfile.ZIP_DEFLATED) as out:
        for i, uid in enumerate(picks):
            split = "validation" if i < 60 else "unseen"
            entry = zipfile.ZipInfo(split+"/"+uid+".inkml")
            entry.compress_type = zipfile.ZIP_DEFLATED
            out.writestr(entry, lines.read(uid+".inkml"))
            excluded.add(labels[uid])
        out.writestr(zipfile.ZipInfo("NOTICE.txt"),(BENCH/"NOTICE-ink.txt").read_bytes())
    return picks


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--prefix",type=Path, help="Build cache from the verified prefix")
    args = parser.parse_args()
    if args.prefix:
        cache(args.prefix)
    OUT.mkdir(exist_ok=True,parents=True)
    labels = json.loads((RAW/"lines.json").read_text())
    metadata = [json.loads(s) for s in (RAW/"symbols.jsonl").read_text().splitlines()]
    parents = {m["sourceSampleId"] for m in metadata}
    with zipfile.ZipFile(ARCHIVE) as z:
        old = [meta(ET.fromstring(z.read(n))) for n in z.namelist() if n.endswith(".inkml")]
    excluded = {m["normalizedLabel"] for m in old}
    old_ids = {m["sampleId"] for m in old}
    assert not (old_ids & parents or set(labels) & (parents | old_ids))
    images = {"val":[], "train":[]}
    sources = Counter()
    with np.load(ROOT/"data/processed/math170/dataset.npz") as data:
        seen = {im.tobytes() for split in ["train","val","test"] for im in data[split+"_images"]}

    def add(group, key, origin, uid, split="train"):
        im = np.rint(raster(group,bounds(group))*255).astype("uint8")
        if im.tobytes() in seen:
            return
        seen.add(im.tobytes())
        images[split].append((im, KEYS.index(key),uid))
        sources[origin+"_"+split] += 1

    with zipfile.ZipFile(RAW/"lines.zip") as z:
        picks = fixed_sets(z,labels,excluded,parents)
        with zipfile.ZipFile(RAW/"symbols.zip") as sy:
            names = sorted(sy.namelist())
            random.Random(300).shuffle(names)
            for i,name in enumerate(names):
                ink = ET.fromstring(sy.read(name))
                label = meta(ink)["label"]
                if label in MAP and label not in {".",r"\cdot"}:
                    add(board_strokes(ink),MAP[label],"isolated",Path(name).stem,
                        "val" if i % 6 == 0 else "train")
        print("isolated",sources,flush=True)
        for uid,label in labels.items():
            if label in excluded:
                continue
            keys = target_keys(label)
            if not keys:
                continue
            groups = separate(board_strokes(ET.fromstring(z.read(uid+".inkml"))))
            if len(groups)!=len(keys):
                continue
            # Weak labels: use transcription only when number and reading order match.
            if any(k in {"decimal_point","cdot","comma","prime"} for k in keys):
                continue
            for group,k in zip(groups,keys):
                if sources[k] >= 480:
                    continue
                prev = len(images["train"])
                add(group,k,"aligned",uid)
                sources[k] += int(prev!=len(images["train"]))
    arr = {}
    for split,rows in images.items():
        x,y,ids = zip(*rows)
        assert not (set(ids)&(set(picks)|old_ids))
        arr[split+"_images"]=np.stack(x)
        arr[split+"_labels"]=np.array(y,dtype=np.int64)
        arr[split+"_ids"]=np.array(ids)
    assert not set(arr["val_ids"]) & set(arr["train_ids"])
    np.savez_compressed(OUT/"dataset.npz",**arr)
    stats = dict(isolated_train=sources["isolated_train"],isolated_val=sources["isolated_val"],
                 aligned_train=sources["aligned_train"], train_count=len(images["train"]),
                 classes=int(len(set(arr["train_labels"]))), train_ids=len(set(arr["train_ids"])),
                 line_validation=60,line_unseen=100, excluded_labels=len(excluded), seed=209)
    (OUT/"summary.json").write_text(json.dumps(stats,indent=2))
    print(stats)


if __name__ == "__main__":
    main()
