"""End-to-end recognition on four sets of 20 human-written MathWriting expressions.

Only pen paths enter decode(). No symbol boxes, target lengths or manual edits.
Google LLC, MathWriting 2024 (CC BY-NC-SA 4.0). See docs/handwriting.md.
"""
import argparse
import hashlib
import json
import re
import sys
import zipfile
from pathlib import Path
from xml.etree import ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from mathassistant.expression import WIDTH, HEIGHT, decode
from mathassistant.inference import ModelService

ARCHIVE = ROOT / "data/benchmarks/mathwriting/ink80.zip"
DIGEST = "8acc707abd0ce25136654fbf026bb7625c0ddffd39f0a5193b2b3b41a64625d0"
SPLITS = ("final", "short", "test", "holdout")
OUT = ROOT / "artifacts/evaluation/handwriting170"


def notation(label):
    """Ignore command spacing and upright function style. Preserve case and scripts."""
    label = re.sub(r"\\(sin|cos|tan|log|ln|lim)(?![A-Za-z])", r"\1", label)
    return re.findall(r"\\[A-Za-z]+|[^\s]", label)


def samples(split):
    if not ARCHIVE.exists() or hashlib.sha256(ARCHIVE.read_bytes()).hexdigest() != DIGEST:
        raise SystemExit(f"笔迹文件缺失或已更改，请核对 {ARCHIVE}")
    records = []
    with zipfile.ZipFile(ARCHIVE) as archive:
        for name in archive.namelist():
            if not name.startswith(split + "/") or not name.endswith(".inkml"):
                continue
            ink = ET.fromstring(archive.read(name))
            meta = {a.get("type"): a.text for a in ink.findall("{*}annotation")}
            original = "test" if split == "test" else "train"
            if (meta["splitTagOriginal"] != original or meta["inkCreationMethod"] != "human"
                    or meta["sampleId"] != Path(name).stem):
                raise ValueError(f"样本信息异常 {name}")
            label = meta["normalizedLabel"]
            count = sum(p not in {"{", "}", "_", "^"} for p in notation(label))
            records.append((count, meta["sampleId"], label, ink))
    if len(records) != 20 or len({r[1] for r in records}) != 20:
        raise ValueError("每组应有 20 条不同的笔迹")
    return records


def board_strokes(ink):
    """Fit the entire formula with a single scale, preserving gaps and stroke order."""
    lines = [[tuple(map(float, p.split()[:2])) for p in t.text.strip().split(",")]
             for t in ink.findall("{*}trace")]
    xs, ys = zip(*(p for stroke in lines for p in stroke))
    dx, dy = max(xs) - min(xs), max(ys) - min(ys)
    scale = min((WIDTH - 140) / max(dx, 1), 130 / max(dy, 1))
    cx, cy = (min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2
    return [[[round(WIDTH/2 + (x-cx)*scale), round(HEIGHT/2 + (y-cy)*scale)]
             for x, y in stroke] for stroke in lines]


def distance(left, right):
    """Unit-cost insertions, deletions and substitutions of notation tokens."""
    prev = list(range(len(right) + 1))
    for i, x in enumerate(left, start=1):
        row = [i]
        for j, y in enumerate(right, start=1):
            row.append(min(prev[j]+1, row[-1]+1, prev[j-1]+(x != y)))
        prev = row
    return prev[-1]


def run(split, service):
    rows = []
    for count, uid, target, ink in samples(split):
        strokes = board_strokes(ink)
        result = decode(service, {"pending": strokes, "split": True})
        tokens, output = result["tokens"], result["latex"]
        expected, actual = notation(target), notation(output)
        rows.append(dict(id=uid, target=target, output=output, exact=expected == actual,
                         symbols=count, groups=len(tokens), edits=distance(expected, actual),
                         raw=[t["raw"] for t in tokens], keys=[t["key"] for t in tokens],
                         positions=[t["position"] for t in tokens]))
    return {"source": ARCHIVE.name, "split": split, "model": "math170 ensemble",
            "samples": len(rows), "exact": sum(r["exact"] for r in rows),
            "edits": sum(r["edits"] for r in rows),
            "target_tokens": sum(len(notation(r["target"])) for r in rows),
            "rows": rows}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--split", choices=[*SPLITS, "all"], default="final")
    parser.add_argument("--out", type=Path, default=OUT)
    args = parser.parse_args()
    service = ModelService(ROOT/"models_math170", "math170")
    args.out.mkdir(exist_ok=True, parents=True)
    for split in (SPLITS if args.split == "all" else [args.split]):
        report = run(split, service)
        path = args.out / (split + ".json")
        path.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf8")
        for row in report["rows"]:
            print(row["symbols"], row["groups"], row["target"], "=>", row["output"])
        print({k:v for k, v in report.items() if k != "rows"})
