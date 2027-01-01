"""第 3 步：把桌面 hand_written_data 清洗、去重、分层划分成可训练数据。

原始文件夹只读，不修改、不重命名。输出全部写到项目内的
data/processed/hand23/。

处理顺序（顺序很重要）：
  1. 扫描目录：文件夹名就是标签；忽略隐藏的系统文件/非图片文件。
  2. 逐张解码 + 用与网页端相同的 preprocess_image 预处理，无法解码/空白的剔除。
  3. 按原始文件 SHA-256 找完全重复：同类重复只保留一个；跨类重复全部剔除。
  4. 去重之后，再按类别分层随机划分为 train / val / test = 70% / 15% / 余数。
  5. 写出 dataset.npz、class_names.json、manifest.csv、exclusions.csv、summary.json。

用法（在项目根目录、已安装 Pillow 和 numpy 的环境里）：
    python scripts/prepare_hand23.py
    python scripts/prepare_hand23.py --input "D:/我的数据/hand_written_data/dataset"
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import sys
import time
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from mathassistant.preprocessing import preprocess_image  # noqa: E402

IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".bmp", ".webp"}
DISPLAY = {
    "add": "+", "sub": "−", "mul": "×", "div": "÷", "eq": "=", "dec": ".",
    "integral": "∫", "sum": "∑", "sqrt": "√", "pi": "π",
    "x": "x", "y": "y", "z": "z",
    **{str(i): str(i) for i in range(10)},
}


def main() -> None:
    parser = argparse.ArgumentParser(description="清洗、去重并分层划分桌面手写数据")
    parser.add_argument("--input", default=str(Path.home() / "Desktop" / "hand_written_data" / "dataset"))
    parser.add_argument("--output", default=str(ROOT / "data" / "processed" / "hand23"))
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--train-ratio", type=float, default=0.70)
    parser.add_argument("--val-ratio", type=float, default=0.15)
    parser.add_argument("--stage", choices=["audit", "all"], default="all", help="audit=只盘点、查坏图和重复，不写划分结果；all=完成全部步骤")
    args = parser.parse_args()
    src = Path(args.input)
    out = Path(args.output)
    if not src.is_dir():
        raise SystemExit(f"输入目录不存在：{src}")
    t0 = time.time()
    folders = sorted(p for p in src.iterdir() if p.is_dir())
    labels = [p.name for p in folders]
    if not labels:
        raise SystemExit(f"没有找到类别文件夹：{src}")
    out.mkdir(parents=True, exist_ok=True)
    print(f"输入：{src}\n发现 {len(labels)} 个类别文件夹：{', '.join(labels)}", flush=True)

    exclusions: list[dict] = []
    rows_by_class: dict[str, list[dict]] = defaultdict(list)
    raw_counts: dict[str, int] = {}
    # ── 1. 扫描、解码检查、统一预处理 ──────────────────────────────────
    for folder in folders:
        label = folder.name
        raw_n = 0
        for file in sorted(p for p in folder.rglob("*") if p.is_file()):
            rel = f"{label}/{file.relative_to(folder).as_posix()}"
            if file.name.startswith(".") or file.suffix.lower() not in IMAGE_EXTS:
                exclusions.append({"source_relpath": rel, "label": label, "reason": "non_image_or_hidden_file", "detail": "不是图片，直接忽略（不是脏图）"})
                continue
            raw_n += 1
            data = file.read_bytes()
            digest = hashlib.sha256(data).hexdigest()
            try:
                with Image.open(io.BytesIO(data)) as im:
                    prep = preprocess_image(im.copy())
            except Exception as exc:
                exclusions.append({"source_relpath": rel, "label": label, "sha256": digest, "reason": "unreadable_or_blank", "detail": f"{type(exc).__name__}: {str(exc)[:100]}"})
                continue
            rows_by_class[label].append({"source_relpath": rel, "label": label, "sha256": digest, "prep": prep})
        raw_counts[label] = raw_n
        print(f"  扫描 {label:9s}: {raw_n:4d} 张图片", flush=True)

    # ── 2. 按内容哈希去重（必须发生在划分之前） ─────────────────────────
    all_rows = [r for label in labels for r in rows_by_class[label]]
    by_hash: dict[str, list[dict]] = defaultdict(list)
    for r in all_rows:
        by_hash[r["sha256"]].append(r)
    accepted: list[dict] = []
    dup_groups = 0
    for digest, group in by_hash.items():
        if len(group) > 1:
            dup_groups += 1
        labs = {r["label"] for r in group}
        if len(labs) > 1:
            # 同一张图有两个标签，无法判断哪个对 → 全部不用，交人工确认。
            for r in group:
                exclusions.append({"source_relpath": r["source_relpath"], "label": r["label"], "sha256": digest, "reason": "cross_label_duplicate", "detail": "跨类别完全重复：" + ", ".join(x["source_relpath"] for x in sorted(group, key=lambda x: x["source_relpath"]))})
            continue
        group = sorted(group, key=lambda r: r["source_relpath"])
        accepted.append(group[0])
        for r in group[1:]:
            exclusions.append({"source_relpath": r["source_relpath"], "label": r["label"], "sha256": digest, "reason": "duplicate_within_class", "detail": f"与 {group[0]['source_relpath']} 内容完全相同，只保留排序靠前的一张"})

    if args.stage == "audit":
        reasons = Counter(e["reason"] for e in exclusions)
        same_class_groups = sum(1 for g in by_hash.values() if len(g) > 1 and len({r["label"] for r in g}) == 1)
        cross_groups = sum(1 for g in by_hash.values() if len({r["label"] for r in g}) > 1)
        print("\n========== 盘点结果（还没有划分，也没有写训练文件） ==========")
        print(f"23个类别的图片总数：{sum(raw_counts.values())}")
        print(f"坏图/空白图：{reasons.get('unreadable_or_blank', 0)}")
        print(f"同类完全重复：{same_class_groups} 组，多出来的副本 {reasons.get('duplicate_within_class', 0)} 张（划分时应只保留一张）")
        print(f"跨类别重复冲突：{cross_groups} 组，涉及 {reasons.get('cross_label_duplicate', 0)} 张")
        print(f"如果现在去重，预计保留：{len(accepted)} 张唯一图片")
        print("原始文件保持只读，没有被修改，也没有生成 dataset.npz。")
        return

    # ── 3. 去重之后才划分：每个类别内部固定随机种子 ──────────────────
    rng = np.random.default_rng(args.seed)
    for label in labels:
        rows = sorted((r for r in accepted if r["label"] == label), key=lambda r: r["source_relpath"])
        order = rng.permutation(len(rows))
        n = len(rows)
        n_train = int(n * args.train_ratio)
        n_val = int(n * args.val_ratio)
        for rank, idx in enumerate(order):
            row = rows[int(idx)]
            row["label_index"] = labels.index(label)
            row["split"] = "train" if rank < n_train else ("val" if rank < n_train + n_val else "test")
    hash_splits: dict[str, set[str]] = defaultdict(set)
    for r in accepted:
        hash_splits[r["sha256"]].add(r["split"])
    assert all(len(v) == 1 for v in hash_splits.values()), "数据泄漏自检失败"

    # ── 4. 写出给模型训练用的数组和供人检查的清单 ────────────────────
    arrays: dict[str, list] = {"train_images": [], "train_labels": [], "val_images": [], "val_labels": [], "test_images": [], "test_labels": []}
    manifest: list[dict] = []
    for label in labels:
        for split in ("train", "val", "test"):
            for row in sorted((r for r in accepted if r["label"] == label and r["split"] == split), key=lambda r: r["source_relpath"]):
                arrays[f"{split}_images"].append(row["prep"].preview)
                arrays[f"{split}_labels"].append(row["label_index"])
                manifest.append({"split": split, "label_index": row["label_index"], "label": label, "display": DISPLAY.get(label, label), "source_relpath": row["source_relpath"], "sha256": row["sha256"], "bbox_w": row["prep"].bbox_wh[0], "bbox_h": row["prep"].bbox_wh[1], "source_polarity": row["prep"].source_polarity})
    for key in list(arrays):
        arrays[key] = np.stack(arrays[key]).astype(np.uint8) if "images" in key else np.asarray(arrays[key], dtype=np.int64)
    np.savez_compressed(out / "dataset.npz", **arrays)
    with (out / "manifest.csv").open("w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=list(manifest[0].keys()))
        w.writeheader()
        w.writerows(manifest)
    with (out / "exclusions.csv").open("w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=["source_relpath", "label", "sha256", "reason", "detail"])
        w.writeheader()
        w.writerows(exclusions)
    class_info = [{"index": i, "label": label, "display": DISPLAY.get(label, label)} for i, label in enumerate(labels)]
    (out / "class_names.json").write_text(json.dumps(class_info, ensure_ascii=False, indent=2), encoding="utf-8")
    per_class = {}
    for label in labels:
        per_class[label] = {
            "raw_images": raw_counts[label],
            "kept": sum(1 for r in accepted if r["label"] == label),
            "removed_invalid": sum(1 for e in exclusions if e["label"] == label and e["reason"] == "unreadable_or_blank"),
            "removed_duplicate_or_conflict": sum(1 for e in exclusions if e["label"] == label and e["reason"] in {"duplicate_within_class", "cross_label_duplicate"}),
            **{s: sum(1 for r in accepted if r["label"] == label and r["split"] == s) for s in ("train", "val", "test")},
        }
    summary = {
        "input": str(src), "seed": args.seed, "raw_image_files": sum(raw_counts.values()),
        "invalid_or_blank": sum(e["reason"] == "unreadable_or_blank" for e in exclusions),
        "non_image_files_ignored": sum(e["reason"] == "non_image_or_hidden_file" for e in exclusions),
        "exact_duplicate_groups": dup_groups,
        "within_class_copies_removed": sum(e["reason"] == "duplicate_within_class" for e in exclusions),
        "cross_label_conflicts_removed": sum(e["reason"] == "cross_label_duplicate" for e in exclusions),
        "kept_unique_images": len(accepted), "per_class": per_class,
        "splits": {s: int(len(arrays[f"{s}_labels"])) for s in ("train", "val", "test")},
        "canonical_input": "28x28 uint8, bright ink on dark, normalized by model metadata at training/serving time",
    }
    (out / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    print("\n类别       原始  剔除后保留  train  val  test")
    for label in labels:
        p = per_class[label]
        print(f"{label:9s} {p['raw_images']:5d} {p['kept']:9d} {p['train']:6d} {p['val']:4d} {p['test']:5d}")
    print(f"\n原始图片 {summary['raw_image_files']}；坏图/空白 {summary['invalid_or_blank']}；完全重复组 {dup_groups}；同类多删 {summary['within_class_copies_removed']}；跨类冲突删除 {summary['cross_label_conflicts_removed']}；最终保留 {len(accepted)}")
    print(f"划分：train={summary['splits']['train']} val={summary['splits']['val']} test={summary['splits']['test']}；用时 {time.time()-t0:.1f}s")
    print(f"输出目录：{out}\n泄漏检查通过：任何一张保留图片只属于一个集合。")


if __name__ == "__main__":
    main()
