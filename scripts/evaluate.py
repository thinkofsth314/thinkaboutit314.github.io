"""Evaluate saved checkpoints on the held-out test split and export report assets.

Outputs under artifacts/evaluation/<profile>/:
  metrics.json, model_comparison.csv, per_class_f1.csv, confusion_<model>.csv/.svg,
  predictions.csv, top_confusions.csv, misclassified_<model>.png, summary.md

Latency is single-image CPU forward latency measured in this process. It is
useful for relative comparison only; absolute values depend on hardware and
thread count. No test image is used for training or checkpoint selection.
"""

from __future__ import annotations

from html import escape
import argparse
import csv
import json
import statistics
import sys
import time
from collections import Counter
from pathlib import Path

import numpy as np
import torch
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from mathassistant.inference import EXPERIMENTS, ModelService  # noqa: E402
from mathassistant.models import count_parameters  # noqa: E402
from mathassistant.preprocessing import PreprocessResult  # noqa: E402


def percentile(values: list[float], q: float) -> float:
    return float(np.percentile(np.asarray(values, dtype=np.float64), q))


def heatmap_svg(title: str, matrix: np.ndarray, glyphs: list[str]) -> str:
    n = len(glyphs)
    cell, left, top = 32, 72, 92
    w, h = left + n * cell + 34, top + n * cell + 66
    vmax = max(1, int(matrix.max()))
    out = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" role="img" aria-label="Confusion matrix for {title}">',
        f'<rect width="{w}" height="{h}" rx="16" fill="#fffdf9"/>',
        '<g font-family="Segoe UI, Microsoft YaHei, sans-serif">',
        f'<text x="{left}" y="33" font-size="20" font-weight="700" fill="#11213b">Confusion matrix · {title}</text>',
        f'<text x="{left}" y="53" font-size="11" fill="#64748b">Held-out public test split · rows = true label, columns = predicted label · darker = more images</text>',
        f'<text x="{left + n*cell/2}" y="75" text-anchor="middle" font-size="11" font-weight="700" letter-spacing="1.2" fill="#475569">PREDICTED</text>',
        f'<text x="20" y="{top + n*cell/2}" text-anchor="middle" font-size="11" font-weight="700" letter-spacing="1.2" fill="#475569" transform="rotate(-90 20 {top + n*cell/2})">TRUE</text>',
    ]
    for i, g in enumerate(glyphs):
        cx = left + i * cell + cell / 2
        out.append(f'<text x="{cx}" y="{top - 8}" text-anchor="middle" font-size="17" font-weight="600" fill="#334155">{escape(g)}</text>')
        cy = top + i * cell + cell / 2 + 6
        out.append(f'<text x="{left - 12}" y="{cy}" text-anchor="end" font-size="17" font-weight="600" fill="#334155">{escape(g)}</text>')
    for r in range(n):
        for c in range(n):
            val = int(matrix[r, c])
            x, y = left + c * cell, top + r * cell
            if val == 0:
                fill = "#f7f4ed"
            else:
                strength = (val / vmax) ** 0.55
                # Cream -> steel blue -> deep navy on the diagonal; errors orange.
                if r == c:
                    fill = f"rgb({int(37 - 16*strength)},{int(87 - 30*strength)},{int(180 - 70*strength)})"
                else:
                    fill = f"rgb({int(253 - 10*strength)},{int(232 - 102*strength)},{int(208 - 160*strength)})"
            out.append(f'<rect x="{x+1}" y="{y+1}" width="{cell-2}" height="{cell-2}" rx="4" fill="{fill}"/>')
            if val > 0:
                light = (r == c and val / vmax > 0.42) or (r != c and val / vmax > 0.60)
                color = "#ffffff" if light else "#24324a"
                out.append(f'<text x="{x+cell/2}" y="{y+cell/2+4}" text-anchor="middle" font-size="10.5" font-weight="600" fill="{color}">{val}</text>')
    out.append(f'<text x="{left}" y="{h-22}" font-size="10.5" fill="#7c8798">Dark blue cells on the diagonal are correct. Off-diagonal cells show where the model confuses two symbols.</text>')
    out.append("</g></svg>")
    return "".join(out)


def failure_montage(rows: list[dict], out_path: Path, test_images: np.ndarray, title: str) -> None:
    failures = [r for r in rows if not r["correct"]]
    # Confidently wrong first: most informative for error analysis.
    failures.sort(key=lambda r: r["confidence"], reverse=True)
    showcase = failures[:24]
    tw, th = 96, 118
    cols = 8
    nrows = max(1, (len(showcase) + cols - 1) // cols)
    canvas = Image.new("RGB", (cols * tw + 24, nrows * th + 64), "#fffdf9")
    draw = ImageDraw.Draw(canvas)
    draw.text((16, 13), f"{title}: held-out test errors (confidently wrong first)" if failures else f"{title}: zero held-out test errors", fill="#11213b")
    if not failures:
        canvas = Image.new("RGB", (560, 100), "#fffdf9")
        ImageDraw.Draw(canvas).text((18, 30), f"{title}: zero held-out test errors", fill="#11213b")
    for i, row in enumerate(showcase):
        x0 = 16 + (i % cols) * tw
        y0 = 52 + (i // cols) * th
        img = Image.fromarray(test_images[row["index"]].astype(np.uint8), mode="L").resize((76, 76), Image.Resampling.NEAREST).convert("RGB")
        canvas.paste(img, (x0 + 7, y0))
        draw.text((x0 + 4, y0 + 80), f"true: {row['true_key']}", fill="#11213b")
        draw.text((x0 + 4, y0 + 94), f"pred: {row['pred_key']}  {row['confidence']*100:.0f}%", fill="#b14a25")
    out_path.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(out_path)


def main() -> None:
    parser = argparse.ArgumentParser(description="Evaluate trained checkpoints")
    parser.add_argument("--profile", default="public15")
    parser.add_argument("--models-dir", default=None)
    parser.add_argument("--data", default=None)
    parser.add_argument("--out-dir", default=None)
    args = parser.parse_args()
    if args.models_dir is None:
        args.models_dir = str(ROOT / ("models_"+args.profile if args.profile in ("math90","math165","math170") else "models"))
    data_path = Path(args.data) if args.data else ROOT / "data" / "processed" / args.profile / "dataset.npz"
    out_dir = Path(args.out_dir) if args.out_dir else ROOT / "artifacts" / "evaluation" / args.profile
    out_dir.mkdir(parents=True, exist_ok=True)
    service = ModelService(args.models_dir, args.profile)
    if not service.has_models:
        raise SystemExit(f"没有已加载模型：{service.unavailable}")
    data = np.load(data_path)
    test_x = data["test_images"]
    test_y = data["test_labels"].astype(np.int64)
    classes = service.classes
    glyphs = [s.glyph for s in classes]
    n = len(glyphs)
    all_predictions: list[dict] = []
    metrics: dict[str, dict] = {}
    rows_md = []
    material_rows = [(r["index"], np.asarray(r["image"], dtype=np.uint8)) for r in []]
    # Keep only images needed by failure montage (uint8 arrays).
    for exp in service.available:
        spec = EXPERIMENTS[exp]
        model = service.loaded[exp]["model"]
        mean, std = service.loaded[exp]["mean"], service.loaded[exp]["std"]
        records: list[dict] = []
        t_wall = time.perf_counter()
        for idx in range(len(test_y)):
            arr = test_x[idx].astype(np.float32) / 255.0
            prep = PreprocessResult(canonical=arr, preview=np.asarray(test_x[idx], dtype=np.uint8), source_polarity="ink_map", bbox_wh=(0, 0))
            pred = service._predict_one(exp, prep)
            true_idx = int(test_y[idx])
            true_key = classes[true_idx].key
            records.append(
                {
                    "model": exp,
                    "index": idx,
                    "true_index": true_idx,
                    "true_key": true_key,
                    "true_glyph": glyphs[true_idx],
                    "pred_index": service.key_to_index[pred.key],
                    "pred_key": pred.key,
                    "pred_glyph": pred.glyph,
                    "confidence": pred.confidence,
                    "correct": pred.key == true_key,
                    "latency_ms": pred.latency_ms,
                }
            )
        all_predictions.extend(records)
        y_true = np.array([r["true_index"] for r in records], dtype=np.int64)
        y_pred = np.array([r["pred_index"] for r in records], dtype=np.int64)
        cm = np.zeros((n, n), dtype=np.int64)
        np.add.at(cm, (y_true, y_pred), 1)
        per_class = []
        for k in range(n):
            tp = int(cm[k, k])
            fp = int(cm[:, k].sum()) - tp
            fn = int(cm[k, :].sum()) - tp
            precision = tp / (tp + fp) if tp + fp else 0.0
            recall = tp / (tp + fn) if tp + fn else 0.0
            f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
            per_class.append({"key": classes[k].key, "glyph": classes[k].glyph, "zh": classes[k].zh, "precision": precision, "recall": recall, "f1": f1, "support": int(cm[k].sum())})
        accuracy = float(np.trace(cm) / max(1, cm.sum()))
        macro_f1 = float(np.mean([r["f1"] for r in per_class]))
        weighted_f1 = float(sum(r["f1"] * r["support"] for r in per_class) / max(1, cm.sum()))
        lat = [r["latency_ms"] for r in records]
        confusions = []
        for i in range(n):
            for j in range(n):
                if i != j and cm[i, j] > 0:
                    confusions.append({"true_key": classes[i].key, "true_glyph": classes[i].glyph, "pred_key": classes[j].key, "pred_glyph": classes[j].glyph, "count": int(cm[i, j])})
        confusions.sort(key=lambda r: r["count"], reverse=True)
        wrong = len(y_true) - int((y_true == y_pred).sum())
        wrong_conf = [r["confidence"] for r in records if not r["correct"]]
        right_conf = [r["confidence"] for r in records if r["correct"]]
        entry = {
            "experiment": exp,
            "title": spec["title"],
            "parameters": count_parameters(model),
            "test_size": int(len(y_true)),
            "correct": int(len(y_true) - wrong),
            "errors": int(wrong),
            "accuracy": accuracy,
            "macro_f1": macro_f1,
            "weighted_f1": weighted_f1,
            "latency_ms": {"mean": statistics.fmean(lat), "median": statistics.median(lat), "p95": percentile(lat, 95), "p99": percentile(lat, 99), "min": min(lat), "max": max(lat), "measurement": "single-image CPU forward + softmax, includes Python/torch call overhead"},
            "mean_confidence": statistics.fmean([r["confidence"] for r in records]),
            "mean_confidence_correct": statistics.fmean(right_conf) if right_conf else 0.0,
            "mean_confidence_wrong": statistics.fmean(wrong_conf) if wrong_conf else None,
            "per_class": per_class,
            "top_confusions": confusions[:12],
            "elapsed_seconds": time.perf_counter() - t_wall,
        }
        metrics[exp] = entry
        with (out_dir / f"confusion_{exp}.csv").open("w", encoding="utf-8-sig", newline="") as f:
            writer = csv.writer(f)
            writer.writerow([r"true\pred", *glyphs])
            writer.writerows([glyphs[i], *cm[i].tolist()] for i in range(n))
        (out_dir / f"confusion_{exp}.svg").write_text(heatmap_svg(spec["title"], cm, glyphs), encoding="utf-8")
        failure_montage(records, out_dir / f"misclassified_{exp}.png", test_x, spec["title"])
        print(f"{spec['title']:9s} acc={accuracy*100:.2f}% macroF1={macro_f1:.4f} errors={wrong}/{len(y_true)} p50={entry['latency_ms']['median']:.3f}ms p95={entry['latency_ms']['p95']:.3f}ms params={entry['parameters']:,}", flush=True)

    with (out_dir / "metrics.json").open("w", encoding="utf-8") as f:
        json.dump({"profile": args.profile, "test_size": int(len(test_y)), "classes": [{"key": s.key, "glyph": s.glyph, "zh": s.zh} for s in classes], "models": metrics}, f, ensure_ascii=False, indent=2)
    with (out_dir / "model_comparison.csv").open("w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f)
        w.writerow(["model", "parameters", "test_n", "accuracy", "macro_f1", "weighted_f1", "latency_mean_ms", "latency_p50_ms", "latency_p95_ms", "errors"])
        for exp, m in metrics.items():
            w.writerow([m["title"], m["parameters"], m["test_size"], f"{m['accuracy']:.6f}", f"{m['macro_f1']:.6f}", f"{m['weighted_f1']:.6f}", f"{m['latency_ms']['mean']:.4f}", f"{m['latency_ms']['median']:.4f}", f"{m['latency_ms']['p95']:.4f}", m["errors"]])
    with (out_dir / "per_class_f1.csv").open("w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f)
        w.writerow(["model", "key", "glyph", "zh", "precision", "recall", "f1", "support"])
        for exp, m in metrics.items():
            for r in m["per_class"]:
                w.writerow([m["title"], r["key"], r["glyph"], r["zh"], f"{r['precision']:.6f}", f"{r['recall']:.6f}", f"{r['f1']:.6f}", r["support"]])
    with (out_dir / "predictions.csv").open("w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=list(all_predictions[0].keys()))
        w.writeheader()
        w.writerows(all_predictions)
    with (out_dir / "top_confusions.csv").open("w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f)
        w.writerow(["model", "true_key", "true_glyph", "pred_key", "pred_glyph", "count"])
        for exp, m in metrics.items():
            for r in m["top_confusions"]:
                w.writerow([m["title"], r["true_key"], r["true_glyph"], r["pred_key"], r["pred_glyph"], r["count"]])
    lines = [
        "# 留出测试集自动评估摘要",
        "",
        f"- 数据配置：`{args.profile}`；测试集 n = {len(test_y)}（从未用于训练或选模型）",
        "- 延迟：同机、CPU、batch=1、softmax 含在内；只用于相对比较。",
        "",
        "| 模型 | 参数量 | 准确率 | Macro-F1 | Weighted-F1 | 延迟中位数 ms | 延迟 P95 ms | 错分数 |",
        "|---|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for exp, m in metrics.items():
        lines.append(f"| {m['title']} | {m['parameters']:,} | {m['accuracy']*100:.2f}% | {m['macro_f1']:.4f} | {m['weighted_f1']:.4f} | {m['latency_ms']['median']:.3f} | {m['latency_ms']['p95']:.3f} | {m['errors']}/{m['test_size']} |")
    lines += ["", "## 各模型最常见的真实→预测混淆", ""]
    for exp, m in metrics.items():
        pairs = "；".join(f"真 {r['true_glyph']}({r['true_key']}) → 预测 {r['pred_glyph']}({r['pred_key']})：{r['count']} 次" for r in m["top_confusions"][:5]) or "无"
        lines.append(f"- **{m['title']}**：{pairs}")
    lines += ["", "> 这些是公开留出集上的数字，不等于手绘真实测试成绩。后者请用 `artifacts/handdrawn_test/` 独立统计。", ""]
    (out_dir / "summary.md").write_text("\n".join(lines), encoding="utf-8")
    print(f"已写入 {out_dir}")


if __name__ == "__main__":
    main()
