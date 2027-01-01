"""用230张真实手绘测试卡评估 MLP / SmallCNN / AugCNN。

读取：
  artifacts/handdrawn_test/labels_draft.csv  人工确认/核对的真值与每条保存的预测
  artifacts/test_runs/<case_id>/prediction.json  实时推理时保存的各模型置信度、延迟

写出 artifacts/evaluation/handdrawn/：
  summary.md, metrics.json, model_comparison.csv, per_class_f1.csv,
  predictions_long.csv, failures.csv, confusion_<model>.csv

注意：这是真实手绘外部测试，与公开数据划分独立。不重新训练、不根据结果删错例。
"""
from __future__ import annotations

import argparse
import csv
import json
import statistics
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DISPLAY = {
    "add": "+", "plus": "+", "sub": "−", "minus": "−", "mul": "×", "times": "×",
    "div": "÷", "eq": "=", "equal": "=", "dec": ".", "decimal_point": ".",
    "integral": "∫", "sum": "∑", "pi": "π", "sqrt": "√", "0": "0", "1": "1", "2": "2",
    "3": "3", "4": "4", "5": "5", "6": "6", "7": "7", "8": "8", "9": "9",
    "x": "x", "y": "y", "z": "z", "alpha": "α", "beta": "β", "theta": "θ", "lambda": "λ",
    "partial": "∂", "infinity": "∞",
}
MODEL_META = {
    "mlp": ("MLP", "MLP_prediction"),
    "cnn": ("SmallCNN", "CNN_prediction"),
    "cnn_aug": ("AugCNN", "AugCNN_prediction"),
}


def pct(x: float) -> str:
    return f"{x * 100:.2f}%"


def percentile(values: list[float], q: float) -> float:
    s = sorted(values)
    if not s:
        return 0.0
    k = (len(s) - 1) * q / 100.0
    lo, hi = int(k), min(len(s) - 1, int(k) + 1)
    return s[lo] + (s[hi] - s[lo]) * (k - lo)


def main() -> None:
    parser = argparse.ArgumentParser(description="评估真实手绘230张")
    parser.add_argument("--labels", default=str(ROOT / "artifacts" / "handdrawn_test" / "labels_draft.csv"))
    parser.add_argument("--cases-dir", default=str(ROOT / "artifacts" / "test_runs"))
    parser.add_argument("--output-dir", default=str(ROOT / "artifacts" / "evaluation" / "handdrawn"))
    args = parser.parse_args()
    out = Path(args.output_dir)
    out.mkdir(parents=True, exist_ok=True)
    labels_path = Path(args.labels)
    with labels_path.open(encoding="utf-8-sig", newline="") as f:
        all_rows = list(csv.DictReader(f))
    removed = [r for r in all_rows if r["status"] == "已移出"]
    rows = [r for r in all_rows if r["status"] != "已移出"]
    if len(rows) != 230:
        raise SystemExit(f"期望230张有效手绘卡，当前{len(rows)}；请检查真值表。")
    true_labels = sorted({r["proposed_true_label"] for r in rows})
    counts = Counter(r["proposed_true_label"] for r in rows)
    if len(true_labels) != 23 or set(counts.values()) != {10}:
        raise SystemExit(f"期望23类且每类10张，当前{len(true_labels)}类，数量分布{sorted(set(counts.values()))}")

    # 读取实时推理保存的预测；同时验证每个案例的目录存在且模型输出一致。
    cases_dir = Path(args.cases_dir)
    for r in rows:
        cid = r["case_id"]
        pred_path = cases_dir / cid / "prediction.json"
        if not pred_path.is_file():
            raise SystemExit(f"找不到{ cid }的 prediction.json")
        saved = json.loads(pred_path.read_text(encoding="utf-8"))
        by_exp = {m["experiment"]: m for m in saved["models"]}
        r["_saved"] = by_exp
        for exp, (_, col) in MODEL_META.items():
            if by_exp[exp]["top1"] != r[col]:
                raise SystemExit(f"{cid} {exp} 的保存预测与真值表不一致：{by_exp[exp]['top1']} vs {r[col]}")

    metrics: dict[str, dict] = {}
    long_rows: list[dict] = []
    for exp, (title, col) in MODEL_META.items():
        cm = {t: Counter() for t in true_labels}
        records = []
        for r in rows:
            t, p = r["proposed_true_label"], r[col]
            cm[t][p] += 1
            m = r["_saved"][exp]
            rec = {"model": title, "case_id": r["case_id"], "true_key": t, "true_glyph": DISPLAY.get(t, t),
                   "pred_key": p, "pred_glyph": DISPLAY.get(p, p), "confidence": float(m["confidence"]),
                   "correct": t == p, "latency_ms": float(m["latency_ms"]), "sequence": r["sequence"]}
            records.append(rec)
            long_rows.append(rec)
        correct = sum(rec["correct"] for rec in records)
        per_class = []
        for t in true_labels:
            tp = cm[t][t]
            fp = sum(cm[other][t] for other in true_labels if other != t)
            fn = sum(cm[t][other] for other in true_labels if other != t)
            precision = tp / (tp + fp) if tp + fp else 0.0
            recall = tp / (tp + fn) if tp + fn else 0.0
            f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
            per_class.append({"key": t, "glyph": DISPLAY.get(t, t), "precision": precision, "recall": recall, "f1": f1, "support": int(sum(cm[t].values()))})
        lat = [rec["latency_ms"] for rec in records]
        right_conf = [rec["confidence"] for rec in records if rec["correct"]]
        wrong_conf = [rec["confidence"] for rec in records if not rec["correct"]]
        confusions = []
        for t in true_labels:
            for p, n in cm[t].items():
                if p != t and n:
                    confusions.append({"true_key": t, "true_glyph": DISPLAY.get(t, t), "pred_key": p, "pred_glyph": DISPLAY.get(p, p), "count": n})
        confusions.sort(key=lambda x: (-x["count"], x["true_key"], x["pred_key"]))
        metrics[exp] = {
            "title": title, "n": len(rows), "correct": correct, "errors": len(rows) - correct,
            "accuracy": correct / len(rows), "macro_f1": statistics.fmean(r["f1"] for r in per_class),
            "weighted_f1": sum(r["f1"] * r["support"] for r in per_class) / len(rows),
            "latency_ms": {"p50": percentile(lat, 50), "p95": percentile(lat, 95), "mean": statistics.fmean(lat)},
            "mean_confidence": statistics.fmean(rec["confidence"] for rec in records),
            "mean_confidence_correct": statistics.fmean(right_conf) if right_conf else 0.0,
            "mean_confidence_wrong": statistics.fmean(wrong_conf) if wrong_conf else None,
            "per_class": per_class, "top_confusions": confusions[:15],
        }
        with (out / f"confusion_{exp}.csv").open("w", encoding="utf-8-sig", newline="") as f:
            w = csv.writer(f)
            w.writerow(["true\\pred"] + true_labels)
            for t in true_labels:
                w.writerow([t] + [cm[t][p] for p in true_labels])
        print(f"{title:9s} acc={pct(metrics[exp]['accuracy']):>7s} macroF1={metrics[exp]['macro_f1']:.4f} errors={metrics[exp]['errors']:3d}/230 p50={metrics[exp]['latency_ms']['p50']:.3f}ms p95={metrics[exp]['latency_ms']['p95']:.3f}ms", flush=True)

    # 三模型一致性/集成诊断（仅作分析，不替换主模型报告）。
    all3 = sum(1 for r in rows if all(r[col] == r["proposed_true_label"] for _, col in MODEL_META.values()))
    any3 = sum(1 for r in rows if any(r[col] == r["proposed_true_label"] for _, col in MODEL_META.values()))
    agree = sum(1 for r in rows if len({r[col] for _, col in MODEL_META.values()}) == 1)
    agree_correct = sum(1 for r in rows if len({r[col] for _, col in MODEL_META.values()}) == 1 and r["MLP_prediction"] == r["proposed_true_label"])
    diagnostics = {"all_three_correct": all3, "at_least_one_correct": any3, "all_three_agree": agree, "all_agree_and_correct": agree_correct, "all_agree_but_wrong": agree - agree_correct}

    (out / "metrics.json").write_text(json.dumps({"dataset": "real hand-drawn external test", "n": len(rows), "classes": [{"key": t, "glyph": DISPLAY.get(t, t), "support": counts[t]} for t in true_labels], "models": metrics, "diagnostics": diagnostics, "removed_records_excluded": len(removed)}, ensure_ascii=False, indent=2), encoding="utf-8")
    with (out / "model_comparison.csv").open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(["model", "n", "correct", "errors", "accuracy", "macro_f1", "weighted_f1", "latency_p50_ms", "latency_p95_ms", "mean_confidence", "mean_confidence_correct", "mean_confidence_wrong"])
        for exp, m in metrics.items():
            w.writerow([m["title"], m["n"], m["correct"], m["errors"], f"{m['accuracy']:.6f}", f"{m['macro_f1']:.6f}", f"{m['weighted_f1']:.6f}", f"{m['latency_ms']['p50']:.4f}", f"{m['latency_ms']['p95']:.4f}", f"{m['mean_confidence']:.6f}", f"{m['mean_confidence_correct']:.6f}", "" if m["mean_confidence_wrong"] is None else f"{m['mean_confidence_wrong']:.6f}"])
    with (out / "per_class_f1.csv").open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(["model", "key", "glyph", "precision", "recall", "f1", "support"])
        for exp, m in metrics.items():
            for r in m["per_class"]:
                w.writerow([m["title"], r["key"], r["glyph"], f"{r['precision']:.6f}", f"{r['recall']:.6f}", f"{r['f1']:.6f}", r["support"]])
    with (out / "predictions_long.csv").open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(long_rows[0].keys()))
        w.writeheader()
        w.writerows(long_rows)
    with (out / "failures.csv").open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(["sequence", "case_id", "true_key", "true_glyph", "MLP_pred", "MLP_conf", "CNN_pred", "CNN_conf", "AugCNN_pred", "AugCNN_conf", "which_models_wrong"])
        for r in sorted(rows, key=lambda x: int(x["sequence"])):
            saved = r["_saved"]
            wrong = [MODEL_META[e][0] for e in MODEL_META if saved[e]["top1"] != r["proposed_true_label"]]
            if wrong:
                values = [r["sequence"], r["case_id"], r["proposed_true_label"], DISPLAY.get(r["proposed_true_label"], r["proposed_true_label"])]
                for e in ("mlp", "cnn", "cnn_aug"):
                    values += [saved[e]["top1"], f"{saved[e]['confidence']*100:.1f}%"]
                w.writerow(values + ["、".join(wrong)])
    lines = ["# 真实手绘测试集评估（230张）", "", "- 23类 × 每类10张，独立外部测试；未用于训练、验证或挑选模型。", "- 真值依据手绘原图逐张核对及用户确认的标签；预测来自当时真实推理保存的 prediction.json。", "", "| 模型 | 答对/总数 | 准确率 | Macro-F1 | Weighted-F1 | 错分数 | 延迟中位 ms | P95 ms |", "|---|---:|---:|---:|---:|---:|---:|---:|"]
    for exp, m in metrics.items():
        lines.append(f"| {m['title']} | {m['correct']}/{m['n']} | {pct(m['accuracy'])} | {m['macro_f1']:.4f} | {m['weighted_f1']:.4f} | {m['errors']} | {m['latency_ms']['p50']:.3f} | {m['latency_ms']['p95']:.3f} |")
    lines += ["", f"- 三个模型全部答对：{all3}/230；至少一个模型答对：{any3}/230。", f"- 三个模型意见一致：{agree}/230 张，其中一致且正确 {agree_correct} 张、一致但错误 {agree-agree_correct} 张。", "", "## 每个模型的各类别 F1", ""]
    for exp, m in metrics.items():
        lines.append("### " + m["title"])
        lines.append("")
        lines.append(" ".join(f"{r['glyph']}:{r['f1']:.2f}" for r in m["per_class"]))
        lines.append("")
        lines.append("主要错判：" + ("；".join(f"真{r['true_glyph']}→预测{r['pred_glyph']}×{r['count']}" for r in m["top_confusions"][:8]) or "无"))
        lines.append("")
    lines += ["## 说明", "", "- 手绘与公开数据的笔迹、粗细、绘制工具不同，成绩低于公开测试集正常。", "- 置信度是Softmax概率未经校准；需结合高置信错例分析局限性。", "- 详细逐张结果见 predictions_long.csv，全部错例见 failures.csv。" ]
    (out / "summary.md").write_text("\n".join(lines), encoding="utf-8")
    print(f"一致性诊断：全对{all3}，至少一个对{any3}，三模型一致{agree}（一致且正确{agree_correct}）")
    print(f"已写入 {out}")


if __name__ == "__main__":
    main()
