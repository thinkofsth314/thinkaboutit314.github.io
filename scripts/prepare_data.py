"""Audit, clean, canonicalize and split handwritten symbols without leakage.

The public Kaggle archive contains 19 folders, not the 16 advertised in its
description. For the verified public15 profile we keep digits 0–9 and the five
operators + − × ÷ =. Lowercase x/y/z and the decimal point are out of scope.

Cleaning is deliberately conservative and reproducible:
  1. ignore non-image metadata files (the archive hides a .directory in 9/)
  2. drop cross-label byte-identical duplicates (label conflict -> both out)
  3. keep one copy of within-class byte-identical duplicates
  4. apply optional human exclusion list (configs/manual_exclusions.csv)
  5. split AFTER deduplication, stratified per class
  6. canonicalize with the same code used at inference time

Usage:
    python scripts/prepare_data.py --profile public15
    python scripts/prepare_data.py --profile core16 --extra-dir data/extra/core16
"""

from __future__ import annotations

import argparse
import csv
import json
import sys
import time
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from mathassistant.preprocessing import BlankImageError, preprocess_image  # noqa: E402
from mathassistant.taxonomy import keys_for  # noqa: E402

IMAGE_EXTS = {".png", ".jpg", ".jpeg", ".bmp", ".webp"}
# Actual folder names in sagyamthapa/handwritten-math-symbols -> our canonical keys.
SOURCE_DIR_TO_KEY = {
    **{str(i): str(i) for i in range(10)},
    "add": "plus",
    "sub": "minus",
    "mul": "times",
    "div": "div",
    "eq": "equal",
    "dec": "decimal_point",
    # 2026-12-18: 从 CROHME 衍生公开数据补入的四类，目录名直接使用规范 key。
    "integral": "integral",
    "sum": "sum",
    "pi": "pi",
    "sqrt": "sqrt",
}


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


import hashlib  # noqa: E402  (kept near helper for readability)


def load_manual_exclusions(path: Path | None) -> set[str]:
    if path is None or not path.is_file():
        return set()
    excluded: set[str] = set()
    with path.open(newline="", encoding="utf-8-sig") as f:
        for row in csv.DictReader(f):
            rel = (row.get("source_relpath") or "").strip().replace("\\", "/")
            if rel and not rel.startswith("#"):
                excluded.add(rel)
    return excluded


def main() -> None:
    parser = argparse.ArgumentParser(description="Clean + split + canonicalize symbols")
    parser.add_argument("--profile", choices=["public15", "core16", "full25"], default="public15")
    parser.add_argument("--raw-dir", default=str(ROOT / "data" / "raw" / "handwritten_math_symbols" / "dataset"))
    parser.add_argument("--extra-dir", default=None, help="可选：自建/补充数据，一级子目录名为规范 key，如 pi/、integral/")
    parser.add_argument("--output-root", default=str(ROOT / "data" / "processed"))
    parser.add_argument("--manual-exclusions", default=str(ROOT / "configs" / "manual_exclusions.csv"))
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--train-ratio", type=float, default=0.70)
    parser.add_argument("--val-ratio", type=float, default=0.15)
    parser.add_argument("--min-per-class", type=int, default=50)
    parser.add_argument("--dry-run", action="store_true", help="只审计与统计，不写数据集")
    args = parser.parse_args()
    t0 = time.time()
    wanted = keys_for(args.profile)
    raw_dir = Path(args.raw_dir)
    if not raw_dir.is_dir():
        raise SystemExit(f"找不到原始目录 {raw_dir}，请先运行 scripts/download_data.py")
    excluded_manual = load_manual_exclusions(Path(args.manual_exclusions) if args.manual_exclusions else None)
    out_dir = Path(args.output_root) / args.profile
    out_dir.mkdir(parents=True, exist_ok=True)

    excluded: list[dict] = []
    raw_image_count = 0
    scan: list[dict] = []
    excluded_dirs: Counter = Counter()

    # ── 1. Inventory + decode check ───────────────────────────────────────
    for folder in sorted(p for p in raw_dir.iterdir() if p.is_dir()):
        key = SOURCE_DIR_TO_KEY.get(folder.name)
        for file in sorted(p for p in folder.rglob("*") if p.is_file()):
            rel = f"{folder.name}/{file.relative_to(folder).as_posix()}"
            if file.suffix.lower() not in IMAGE_EXTS:
                excluded.append({"source_relpath": rel, "sha256": "", "key": key or "", "reason": "not_an_image_file", "detail": f"非图片文件 {file.name}"})
                continue
            raw_image_count += 1
            if key is None:
                excluded_dirs[folder.name] += 1
                continue
            if key not in wanted:
                excluded_dirs[f"{folder.name}→{key}"] += 1
                continue
            digest = sha256_file(file)
            if rel in excluded_manual:
                excluded.append({"source_relpath": rel, "sha256": digest, "key": key, "reason": "manual_exclusion", "detail": "人工审核清单"})
                continue
            try:
                with Image.open(file) as im:
                    prep = preprocess_image(im.convert(im.mode))
                scan.append({"source_relpath": rel, "sha256": digest, "key": key, "path": file, "prep": prep})
            except (OSError, ValueError, BlankImageError) as exc:
                excluded.append({"source_relpath": rel, "sha256": digest, "key": key, "reason": "unreadable_or_blank", "detail": f"{type(exc).__name__}: {str(exc)[:90]}"})

    # Optional extra directory: data/extra/<key>/<image>, key must be canonical.
    extra_dir = Path(args.extra_dir) if args.extra_dir else None
    if extra_dir is not None:
        if not extra_dir.is_dir():
            raise SystemExit(f"找不到补充数据目录 {extra_dir}")
        for folder in sorted(p for p in extra_dir.iterdir() if p.is_dir()):
            key = folder.name
            if key not in wanted:
                excluded_dirs[f"extra/{key}"] += sum(1 for p in folder.rglob("*") if p.is_file())
                continue
            for file in sorted(p for p in folder.rglob("*") if p.is_file()):
                rel = f"extra/{key}/{file.relative_to(folder).as_posix()}"
                if file.suffix.lower() not in IMAGE_EXTS:
                    excluded.append({"source_relpath": rel, "sha256": "", "key": key, "reason": "not_an_image_file", "detail": f"非图片文件 {file.name}"})
                    continue
                raw_image_count += 1
                digest = sha256_file(file)
                if rel in excluded_manual:
                    excluded.append({"source_relpath": rel, "sha256": digest, "key": key, "reason": "manual_exclusion", "detail": "人工审核清单"})
                    continue
                try:
                    with Image.open(file) as im:
                        prep = preprocess_image(im.convert(im.mode))
                    scan.append({"source_relpath": rel, "sha256": digest, "key": key, "path": file, "prep": prep})
                except (OSError, ValueError, BlankImageError) as exc:
                    excluded.append({"source_relpath": rel, "sha256": digest, "key": key, "reason": "unreadable_or_blank", "detail": f"{type(exc).__name__}: {str(exc)[:90]}"})

    # ── 2. Exact-hash deduplication, BEFORE any split ─────────────────────
    groups: dict[str, list[dict]] = defaultdict(list)
    for row in scan:
        groups[row["sha256"]].append(row)
    accepted: list[dict] = []
    duplicate_groups = 0
    for digest, rows in groups.items():
        labels = {r["key"] for r in rows}
        if len(rows) > 1:
            duplicate_groups += 1
        if len(labels) > 1:
            for r in rows:
                excluded.append({"source_relpath": r["source_relpath"], "sha256": digest, "key": r["key"], "reason": "cross_label_duplicate", "detail": "与其他类别图片逐字节相同，标签冲突：" + ", ".join(sorted(x["source_relpath"] for x in rows))})
            continue
        rows = sorted(rows, key=lambda r: r["source_relpath"])
        accepted.append(rows[0])
        for r in rows[1:]:
            excluded.append({"source_relpath": r["source_relpath"], "sha256": digest, "key": r["key"], "reason": "duplicate_within_class", "detail": f"保留 {rows[0]['source_relpath']}"})

    # ── 3. Missing classes / sufficiency check ────────────────────────────
    counts = Counter(r["key"] for r in accepted)
    missing = [k for k in wanted if counts[k] == 0]
    short = {k: counts[k] for k in wanted if 0 < counts[k] < args.min_per_class}
    print(f"Profile={args.profile} | wanted={len(wanted)} | raw image files visited={raw_image_count} | kept after dedup={len(accepted)} | duplicates groups={duplicate_groups}")
    for k in wanted:
        print(f"  {k:10s} kept={counts[k]:4d}")
    if missing or short:
        print("\n[数据不完整] 缺少类别：", missing, "；数量不足：", short)
        print("公开 zip 实际只支持 public15。若坚持 core16/full25，请用 --extra-dir 提供缺失类别的授权图片，每类一个规范 key 子目录。")
        for folder, n in sorted(excluded_dirs.items()):
            print(f"  未纳入本次目标的原始目录 {folder}: {n} 张")
        if missing:
            raise SystemExit(2)

    # ── 4. Stratified split (inside each class, after dedup) ──────────────
    rng = np.random.default_rng(args.seed)
    for key in wanted:
        rows = sorted((r for r in accepted if r["key"] == key), key=lambda r: r["source_relpath"])
        idx = rng.permutation(len(rows))
        n = len(rows)
        n_train = int(n * args.train_ratio)
        n_val = int(n * args.val_ratio)
        for rank, original_i in enumerate(idx):
            row = rows[int(original_i)]
            row["split"] = "train" if rank < n_train else ("val" if rank < n_train + n_val else "test")
            row["label"] = wanted.index(key)

    # Leakage self-check: each raw-content hash must occur in exactly one split.
    hash_splits: dict[str, set[str]] = defaultdict(set)
    for r in accepted:
        if "split" in r:
            hash_splits[r["sha256"]].add(r["split"])
    assert all(len(v) == 1 for v in hash_splits.values()), "数据泄漏自检失败：同一哈希跨 split"
    for split in ("train", "val", "test"):
        assert any(r.get("split") == split for r in accepted), f"{split} 为空"

    summary = {
        "profile": args.profile,
        "seed": args.seed,
        "raw_dir": str(raw_dir),
        "class_keys": wanted,
        "raw_image_files_visited": raw_image_count,
        "accepted_total": sum(1 for r in accepted if "split" in r),
        "duplicate_groups": duplicate_groups,
        "excluded_reason_counts": dict(Counter(e["reason"] for e in excluded)),
        "excluded_out_of_scope_dirs": dict(excluded_dirs),
        "counts_by_class_split": {
            k: {s: sum(1 for r in accepted if r.get("key") == k and r.get("split") == s) for s in ("train", "val", "test")}
            for k in wanted
        },
        "canonical": {"canvas": 28, "content": 20, "ink": "bright=ink", "resize": "LANCZOS after crop, aspect preserved"},
    }
    (out_dir / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    with (out_dir / "exclusions.csv").open("w", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(f, fieldnames=["source_relpath", "sha256", "key", "reason", "detail"])
        writer.writeheader()
        writer.writerows(excluded)
    if args.dry_run:
        print("dry-run: 已写 summary/exclusions，不写 dataset.npz")
        return

    # ── 5. Materialize canonical uint8 tensors ─────────────────────────────
    arrays: dict[str, list] = {"train_images": [], "train_labels": [], "val_images": [], "val_labels": [], "test_images": [], "test_labels": []}
    manifest_rows = []
    for key in wanted:
        for split in ("train", "val", "test"):
            for row in sorted((r for r in accepted if r.get("key") == key and r.get("split") == split), key=lambda r: r["source_relpath"]):
                prep = row["prep"]
                arrays[f"{split}_images"].append(prep.preview)
                arrays[f"{split}_labels"].append(row["label"])
                manifest_rows.append(
                    {
                        "split": split,
                        "label": row["label"],
                        "key": key,
                        "source_relpath": row["source_relpath"],
                        "sha256": row["sha256"],
                        "bbox_w": prep.bbox_wh[0],
                        "bbox_h": prep.bbox_wh[1],
                        "source_polarity": prep.source_polarity,
                    }
                )
    for k in list(arrays):
        arrays[k] = np.stack(arrays[k]).astype(np.uint8) if "images" in k else np.asarray(arrays[k], dtype=np.int64)
    np.savez_compressed(out_dir / "dataset.npz", **arrays)
    with (out_dir / "manifest.csv").open("w", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(f, fieldnames=list(manifest_rows[0].keys()))
        writer.writeheader()
        writer.writerows(manifest_rows)
    print(
        f"\n已生成 {out_dir / 'dataset.npz'}：train={len(arrays['train_labels'])} val={len(arrays['val_labels'])} test={len(arrays['test_labels'])}；"
        f"排除明细 {len(excluded)} 条；用时 {time.time()-t0:.1f}s"
    )
    print("真值泄漏自检通过：任一同哈希组只出现在一个 split。")


if __name__ == "__main__":
    main()
