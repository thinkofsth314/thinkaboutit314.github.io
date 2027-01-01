"""Build MathScribe math90 from the existing hand23 split and HASYv2.
Run from the project root: python scripts/prepare_math90.py [--download]
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import random
import shutil
import sys
import urllib.request
import zipfile
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from mathassistant.preprocessing import canonicalize_ink
from mathassistant.taxonomy import HAND23, MATH90, MATH90_ROWS

SOURCE = "https://www.kaggle.com/api/v1/datasets/download/guru001/hasyv2"
SHA = "67e2571c2d533ed67361935d93cdbe26ceb44b2f22c7d90a88e0074f242219e4"
ARCHIVE = ROOT / "data/raw/hasyv2/kaggle.zip"
BASE = ROOT / "data/processed/hand23"
OUT = ROOT / "data/processed/math90"
SPLITS = ("train", "val", "test")
SEED = 42
INDEX = {s.key: i for i, s in enumerate(MATH90)}
# Include some alternate handwriting for existing classes. No HASY '=' or
# decimal separator. Do not substitute a multiplication dot or a capital Sigma.
OLD = {k: k for k in "0123456789xyz"}
OLD.update(plus="+", minus="-", times=r"\times", div=r"\div", integral=r"\int",
           pi=r"\pi", sqrt=r"\sqrt{}", sum=r"\sum")
ALIASES = {**OLD, **{row["key"]: row["latex"] for row in MATH90_ROWS}}


def check_archive(download):
    if not ARCHIVE.exists() and download:
        ARCHIVE.parent.mkdir(parents=True, exist_ok=True)
        temp = ARCHIVE.with_suffix(".part")
        with urllib.request.urlopen(SOURCE, timeout=300) as src, temp.open("wb") as dst:
            shutil.copyfileobj(src, dst)
        if hashlib.sha256(temp.read_bytes()).hexdigest() != SHA:
            raise ValueError("Mirror changed or incomplete download. Verify the archive before use.")
        temp.replace(ARCHIVE)
    if not ARCHIVE.is_file() or hashlib.sha256(ARCHIVE.read_bytes()).hexdigest() != SHA:
        raise ValueError(f"Expected HASYv2 mirror at {ARCHIVE}, SHA-256 {SHA}. Use --download if missing.")


def load_base():
    with (BASE / "manifest.csv").open(encoding="utf-8-sig", newline="") as f:
        records = list(csv.DictReader(f))
    with np.load(BASE / "dataset.npz", allow_pickle=False) as data:
        for split in SPLITS:
            rows = [r for r in records if r["split"] == split]
            for r, x, y in zip(rows, data[split+"_images"], data[split+"_labels"], strict=True):
                assert int(r["label_index"]) == y and 0 <= y < len(HAND23)
                yield dict(split=split, index=int(y), source="hand23", path=r["source_relpath"],
                           raw_label=r["label"], sha256=r["sha256"], image=x)


def read_hasy():
    lookup = {}
    for key, names in ALIASES.items():
        for name in names.split():
            assert name not in lookup
            lookup[name] = INDEX[key]
    with zipfile.ZipFile(io.BytesIO(ARCHIVE.read_bytes())) as z:
        def read_csv(name):
            return csv.DictReader(z.read(name).decode("utf-8-sig").splitlines())

        # Only use the root tree. The mirror duplicates it under hasyv2/.
        test = {Path(r["path"]).name for r in read_csv("classification-task/fold-1/test.csv")}
        labels = list(read_csv("hasy-data-labels.csv"))
        # Three PNG files have no label. Use the published labeled sample count.
        train = {Path(r["path"]).name for r in read_csv("classification-task/fold-1/train.csv")}
        assert not train & test and train | test == {Path(r["path"]).name for r in labels}
        assert len(labels) == 168233 and len({r["latex"] for r in labels}) == 369
        assert not set(lookup).difference(r["latex"] for r in labels)
        for r in labels:
            label = r["latex"]
            if label not in lookup:
                continue
            raw = z.read(r["path"])
            with Image.open(io.BytesIO(raw)) as im:
                assert im.size == (32, 32)
                # HASYv2 has black strokes on white. A circle touching all
                # four edges may fool the upload path's border polarity guess.
                ink = (255.0 - np.asarray(im.convert("L"), dtype=np.float32)) / 255.0
                x = canonicalize_ink(ink, source_polarity="light_background").preview
            yield dict(split="test" if Path(r["path"]).name in test else "train",
                       index=lookup[label], source="HASYv2", path=r["path"], raw_label=label,
                       sha256=hashlib.sha256(raw).hexdigest(), image=x)


def digest(row):
    return hashlib.sha256(row["image"].tobytes()).hexdigest()


def select(base):
    blocked = {digest(r) for r in base}
    grouped = defaultdict(list)
    for r in read_hasy():
        grouped[digest(r)].append(r)
    excluded = []
    pools = defaultdict(list)

    def reject(row, reason):
        excluded.append(dict(path=row["path"], raw_label=row["raw_label"], reason=reason))

    for h, group in grouped.items():
        if h in blocked or len({r["index"] for r in group}) > 1:
            for r in group:
                reject(r, "hand23_overlap" if h in blocked else "label_conflict")
            continue
        # Reserve a duplicate for test if any copy is in the official fold-1 test.
        group.sort(key=lambda r: r["split"] != "test")
        first = group[0]
        pools[first["index"], first["split"]].append(first)
        for r in group[1:]:
            reject(r, "duplicate")

    rng = random.Random(SEED)
    selected = []
    for key in ALIASES:
        idx = INDEX[key]
        cap = 150 if key in OLD else 500
        for part, limit in (("train", cap * 9 // 10), ("test", cap // 10)):
            rows = pools[idx, part]
            rng.shuffle(rows)
            for r in rows[limit:]:
                reject(r, "class_cap")
            keep = rows[:limit]
            if part == "train":
                for r in keep[:round(len(keep)/6)]:
                    r["split"] = "val"
            selected.extend(keep)
    return selected, excluded


def write_csv(name, rows):
    with (OUT / name).open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)


def build():
    base = list(load_base())
    added, excluded = select(base)
    rows = base + added
    assert len({digest(r) for r in rows}) == len(rows)
    assert len({r["sha256"] for r in rows}) == len(rows)
    arrays, manifest = {}, []
    counts = Counter((r["index"], r["split"]) for r in rows)
    for split in SPLITS:
        part = [r for r in rows if r["split"] == split]
        arrays[split+"_images"] = np.stack([r["image"] for r in part])
        arrays[split+"_labels"] = np.array([r["index"] for r in part], dtype=np.int64)
        assert set(arrays[split+"_labels"]) == set(range(len(MATH90)))
        for pos, r in enumerate(part):
            s = MATH90[r["index"]]
            manifest.append(dict(split=split, position=pos, label_index=r["index"], label=s.key,
                                 display=s.glyph, source=r["source"], source_relpath=r["path"],
                                 raw_label=r["raw_label"], sha256=r["sha256"], pixel_sha256=digest(r)))
    stats = []
    old = Counter(r["index"] for r in base)
    new = Counter(r["index"] for r in added)
    for i, s in enumerate(MATH90):
        stats.append(dict(index=i, label=s.key, display=s.glyph, zh=s.zh, group=s.group,
                          hasy_labels=ALIASES.get(s.key, ""), hand23=old[i], HASYv2=new[i],
                          **{p: counts[i,p] for p in SPLITS}, total=old[i]+new[i]))
    summary = dict(profile="math90", seed=SEED, hand23=len(base), HASYv2=len(added),
                   selected_total=len(rows), classes=len(stats), archive_sha256=SHA,
                   splits={p: len(arrays[p+"_labels"]) for p in SPLITS},
                   excluded_hasy=Counter(r["reason"] for r in excluded))
    OUT.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(OUT / "dataset.npz", **arrays)
    write_csv("manifest.csv", manifest)
    write_csv("class_counts.csv", stats)
    write_csv("exclusions.csv", excluded)
    classes = [{k:r[k] for k in ("index", "label", "display")} for r in stats]
    for name, obj in (("class_names", classes), ("summary", summary)):
        (OUT / (name+".json")).write_text(json.dumps(obj, ensure_ascii=False, indent=2), encoding="utf8")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--download", action="store_true", help="Download missing HASYv2 mirror")
    check_archive(parser.parse_args().download)
    build()
