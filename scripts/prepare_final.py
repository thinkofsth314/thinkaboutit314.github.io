"""Draw a new benchmark strictly beyond the original training archive prefix."""
import argparse
import hashlib
import json
from pathlib import Path
import random
import tarfile
import zipfile
from xml.etree import ElementTree as ET

from evaluate_handwriting import SPLITS, samples
from evaluate_ink import expressions
from prepare_ink import RAW, BENCH, PREFIX_SHA, meta, is_short

TAIL_SHA = "feb518784515de856c4198b7b8a14ac4a929354c7d361b66eb5a642dee11e90a"
SEED = 8541


def exclude():
    labels = json.loads((RAW/"lines.json").read_text(encoding="utf8"))
    ids = {json.loads(s)["sourceSampleId"] for s in
           (RAW/"symbols.jsonl").read_text(encoding="utf8").splitlines()}
    labels.update({u:l for split in SPLITS for _,u,l,_ in samples(split)})
    labels.update({u:l for split in ("validation","unseen") for u,l,_ in expressions(split)})
    return ids | set(labels), set(labels.values())


def candidates(prefix, tail):
    for path, digest in ((prefix,PREFIX_SHA), (tail,TAIL_SHA)):
        with path.open("rb") as f:
            if hashlib.file_digest(f,"sha256").hexdigest() != digest:
                raise ValueError(f"Unexpected archive segment: {path}")
    seen, labels = exclude()
    pool = {}
    with prefix.open("rb") as start, tail.open("rb") as end:
        class Segments:
            def read(self, n):
                part = start.read(n)
                return part if len(part)==n else part + end.read(n-len(part))
        with tarfile.open(fileobj=Segments(), mode="r|gz",bufsize=262144) as tar:
            try:
                for entry in tar:
                    if not end.tell() or not entry.name.endswith(".inkml"):
                        continue
                    raw = tar.extractfile(entry).read()
                    a = meta(ET.fromstring(raw))
                    uid, label = a["sampleId"], a.get("normalizedLabel","")
                    if (a["splitTagOriginal"] != "train" or a["inkCreationMethod"] != "human"
                            or uid in seen or label in labels or not is_short(label)):
                        continue
                    if label not in pool or uid<pool[label][0]:
                        pool[label] = (uid,raw)
            except (EOFError,tarfile.ReadError):
                pass  # The final incomplete archive entry is intentionally unused.
    return sorted(pool.values())


def main():
    p = argparse.ArgumentParser()
    p.add_argument("prefix",type=Path)
    p.add_argument("tail",type=Path)
    args = p.parse_args()
    pool = candidates(args.prefix,args.tail)
    print("Eligible distinct new formulas:",len(pool))
    if len(pool) < 160:
        raise ValueError("Too few formulas")
    picks = random.Random(SEED).sample(pool, 160)
    with zipfile.ZipFile(BENCH/"final_round.zip","w") as z:
        for i,(uid,data) in enumerate(picks):
            split = "blind" if i<100 else "dev"
            item = zipfile.ZipInfo(f"{split}/{uid}.inkml")
            item.compress_type=zipfile.ZIP_DEFLATED
            z.writestr(item,data)
        z.writestr(zipfile.ZipInfo("NOTICE.txt"),(BENCH/"NOTICE-final.txt").read_bytes())
    print("blind = 100, dev =",len(picks)-100)


if __name__ == "__main__":
    main()
