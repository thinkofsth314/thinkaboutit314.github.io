"""Checkpoint loading, real forward-pass inference, and local test-case export."""

from __future__ import annotations

import csv
import json
import os
import time
import uuid
from dataclasses import asdict, dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any

import numpy as np
import torch
from PIL import Image

from .models import build_model, count_parameters
from .preprocessing import PreprocessResult, as_pil_preview, preprocess_image
from .taxonomy import Symbol, get_classes

SCHEMA_VERSION = 1

# UI 展示顺序；文件名即前后端/训练脚本的共同契约。
EXPERIMENTS: dict[str, dict[str, str]] = {
    "mlp": {
        "title": "MLP",
        "tagline": "展平像素 · 全连接基线",
        "model_type": "mlp",
        "filename": "mlp.pt",
        "badge": "01",
    },
    "cnn": {
        "title": "SmallCNN",
        "tagline": "窄卷积 · 权重共享提取局部笔画",
        "model_type": "small_cnn",
        "filename": "cnn.pt",
        "badge": "02",
    },
    "cnn_aug": {
        "title": "AugCNN",
        "tagline": "同一 CNN · 旋转/平移/缩放数据增强",
        "model_type": "small_cnn",
        "filename": "cnn_aug.pt",
        "badge": "03",
    },
}


# The original three-model experiments stay reproducible without this optional file.
MODEL_SPECS = {
    **EXPERIMENTS,
    "ink": {"title":"InkCNN", "tagline":"真人笔迹微调 · 适配手写画板",
            "model_type":"small_cnn","filename":"cnn.pt","badge":"04"},
}


@dataclass
class ModelPrediction:
    experiment: str
    title: str
    tagline: str
    glyph: str
    key: str
    zh: str
    confidence: float
    probabilities: list[float]
    latency_ms: float


@dataclass
class UnavailableModel:
    experiment: str
    title: str
    reason: str


@dataclass
class PredictionBundle:
    case_id: str
    timestamp: str
    primary_experiment: str
    predictions: list[ModelPrediction]
    unavailable: list[UnavailableModel] = field(default_factory=list)
    top3: list[dict[str, Any]] = field(default_factory=list)

    @property
    def primary(self) -> ModelPrediction:
        return next(p for p in self.predictions if p.experiment == self.primary_experiment)

    @property
    def all_agree(self) -> bool:
        return len({p.key for p in self.predictions}) == 1

    def summary(self) -> dict[str, Any]:
        return {
            "case_id": self.case_id,
            "primary_experiment": self.primary_experiment,
            "all_agree": self.all_agree,
            "models": [
                {
                    "experiment": p.experiment,
                    "top1": p.key,
                    "glyph": p.glyph,
                    "confidence": round(p.confidence, 6),
                    "latency_ms": round(p.latency_ms, 3),
                }
                for p in self.predictions
            ],
            "top3": [
                {
                    "key": item["key"],
                    "glyph": item["glyph"],
                    "confidence": round(item["confidence"], 6),
                }
                for item in self.top3
            ],
        }


class ModelService:
    """Owns loaded models. Missing/broken checkpoints are reported, never faked."""

    def __init__(self, models_dir: Path | str, profile: str = "core16", *, include_ink: bool = False):
        self.models_dir = Path(models_dir)
        self.ink_path = self.models_dir.parent/"models_math170_ink/cnn.pt"
        self.specs = (MODEL_SPECS if include_ink and profile == "math170" and
                      self.ink_path.is_file() else EXPERIMENTS)
        self.profile = profile
        self.classes: tuple[Symbol, ...] = get_classes(profile)
        self.key_to_index = {s.key: i for i, s in enumerate(self.classes)}
        self.loaded: dict[str, dict[str, Any]] = {}
        self.unavailable: dict[str, str] = {}
        threads = int(os.environ.get("MATHSCRIBE_THREADS", str(max(1, min(2, os.cpu_count() or 1)))))
        torch.set_num_threads(max(1, threads))
        self._load_all()

    def _load_all(self) -> None:
        expected = [s.key for s in self.classes]
        for exp, spec in self.specs.items():
            path = self.ink_path if exp == "ink" else self.models_dir / spec["filename"]
            if not path.is_file():
                self.unavailable[exp] = f"缺少权重 {spec['filename']}，请先训练或向模型同学获取"
                continue
            try:
                # Checkpoints contain only tensors + plain Python metadata written by
                # our own train.py. torch.__version__ is a TorchVersion str subclass in
                # PyTorch 2.6, so allowlist that tiny safe type for weights_only loading.
                try:
                    from torch.torch_version import TorchVersion

                    with torch.serialization.safe_globals([TorchVersion]):
                        payload = torch.load(path, map_location="cpu", weights_only=True)
                except ImportError:
                    payload = torch.load(path, map_location="cpu", weights_only=True)
                if int(payload.get("schema_version", -1)) != SCHEMA_VERSION:
                    raise ValueError("checkpoint schema_version 不匹配")
                if payload.get("model_type") != spec["model_type"]:
                    raise ValueError(f"model_type={payload.get('model_type')!r}，应为 {spec['model_type']!r}")
                keys = payload.get("class_keys")
                if keys != expected:
                    raise ValueError("类别顺序与当前 profile 不一致；换数据配置后需要重训三个模型")
                model = build_model(spec["model_type"], len(expected))
                model.load_state_dict(payload["state_dict"], strict=True)
                model.eval()
                mean = float(payload["input"]["mean"])
                std = float(payload["input"]["std"])
                if not np.isfinite(mean) or not np.isfinite(std) or std <= 0:
                    raise ValueError("标准化参数无效")
                self.loaded[exp] = {
                    "model": model,
                    "mean": mean,
                    "std": std,
                    "metadata": {k: v for k, v in payload.items() if k != "state_dict"},
                }
                # Warm up so the first click is not charged for lazy kernel selection.
                with torch.inference_mode():
                    model(torch.zeros(1, 1, 28, 28))
            except Exception as exc:  # one bad file must not take down the UI
                self.unavailable[exp] = f"权重加载失败：{type(exc).__name__}: {exc}"

    @property
    def available(self) -> list[str]:
        return [exp for exp in self.specs if exp in self.loaded]

    @property
    def has_models(self) -> bool:
        return bool(self.loaded)

    def info(self, exp: str) -> dict[str, Any] | None:
        if exp not in self.loaded:
            return None
        rec = self.loaded[exp]
        meta = rec["metadata"]
        return {
            "parameters": count_parameters(rec["model"]),
            "mean": rec["mean"],
            "std": rec["std"],
            "trained_at": meta.get("trained_at"),
            "profile": meta.get("profile"),
            "train_size": meta.get("train_size"),
        }

    @torch.inference_mode()
    def _predict_one(self, exp: str, prep: PreprocessResult) -> ModelPrediction:
        rec = self.loaded[exp]
        spec = self.specs[exp]
        x = torch.from_numpy(prep.normalized(rec["mean"], rec["std"]).copy()).unsqueeze(0).unsqueeze(0)
        start = time.perf_counter_ns()
        logits = rec["model"](x)
        probs_t = torch.softmax(logits.float(), dim=1)[0]
        probs = probs_t.numpy().astype(np.float64)
        latency_ms = (time.perf_counter_ns() - start) / 1_000_000.0
        best = int(probs.argmax())
        symbol = self.classes[best]
        return ModelPrediction(
            experiment=exp,
            title=spec["title"],
            tagline=spec["tagline"],
            glyph=symbol.glyph,
            key=symbol.key,
            zh=symbol.zh,
            confidence=float(probs[best]),
            probabilities=[float(v) for v in probs],
            latency_ms=latency_ms,
        )

    def predict(
        self,
        image: Image.Image,
        primary: str = "mlp",
        top_k: int = 3,
    ) -> tuple[PreprocessResult, PredictionBundle]:
        if not self.has_models:
            details = "；".join(f"{self.specs[e]['title']}: {r}" for e, r in self.unavailable.items())
            raise RuntimeError(f"没有任何可用模型。{details}")
        if primary not in self.specs:
            raise ValueError(f"未知主模型 {primary!r}")
        if primary not in self.loaded:
            raise ValueError(f"{self.specs[primary]['title']} 未就绪：{self.unavailable.get(primary, '未知原因')}")
        prep = preprocess_image(image)
        now = datetime.now().astimezone()
        predictions = [self._predict_one(exp, prep) for exp in self.available]
        bundle = PredictionBundle(
            case_id=now.strftime("%Y%m%d-%H%M%S") + "-" + uuid.uuid4().hex[:4],
            timestamp=now.isoformat(timespec="seconds"),
            primary_experiment=primary,
            predictions=predictions,
        )
        chosen = bundle.primary
        order = sorted(range(len(chosen.probabilities)), key=lambda i: chosen.probabilities[i], reverse=True)
        bundle.top3 = []
        for rank, idx in enumerate(order[: max(1, top_k)], start=1):
            symbol = self.classes[idx]
            bundle.top3.append(
                {
                    "rank": rank,
                    "key": symbol.key,
                    "glyph": symbol.glyph,
                    "zh": symbol.zh,
                    "en": symbol.en,
                    "confidence": chosen.probabilities[idx],
                }
            )
        return prep, bundle

    def save_case(
        self,
        cases_dir: Path | str,
        image: Image.Image,
        prep: PreprocessResult,
        bundle: PredictionBundle,
        chart_png: bytes | None = None,
    ) -> Path:
        """Persist everything needed to reconstruct a failure case later (local only)."""
        root = Path(cases_dir)
        root.mkdir(parents=True, exist_ok=True)
        case_dir = root / bundle.case_id
        case_dir.mkdir(parents=True, exist_ok=False)
        # Flatten transparency on warm white paper so the saved drawing is easy to
        # paste into slides/reports (raw RGBA can look blank in some viewers).
        if image.mode in {"RGBA", "LA", "PA"} or (image.mode == "P" and "transparency" in image.info):
            rgba = image.convert("RGBA")
            paper = Image.new("RGBA", rgba.size, (255, 253, 248, 255))
            paper.alpha_composite(rgba)
            paper.convert("RGB").save(case_dir / "input_original.png")
        else:
            image.convert("RGB").save(case_dir / "input_original.png")
        as_pil_preview(prep, 280).save(case_dir / "model_input_x10.png")
        if chart_png:
            (case_dir / "comparison.svg").write_bytes(chart_png)
        record = {
            **bundle.summary(),
            "timestamp": bundle.timestamp,
            "app_profile": self.profile,
            "preprocess": {
                "shape": list(prep.canonical.shape),
                "bbox_wh": list(prep.bbox_wh),
                "source_polarity": prep.source_polarity,
            },
            "unavailable_models": {e: r for e, r in self.unavailable.items()},
            "note": "top1/confidence 是模型输出，不是人工真值；请在 failure_log.csv 中人工标注。",
        }
        (case_dir / "prediction.json").write_text(json.dumps(record, ensure_ascii=False, indent=2), encoding="utf-8")
        # Append-only quick index. Do not put commas/newlines into summary fields.
        index_path = root / "index.csv"
        new_file = not index_path.exists()
        with index_path.open("a", newline="", encoding="utf-8-sig") as f:
            writer = csv.writer(f)
            if new_file:
                writer.writerow(["timestamp", "case_id", "primary", "top1_key", "glyph", "confidence", "latency_ms", "all_agree"])
            primary = bundle.primary
            writer.writerow(
                [
                    bundle.timestamp,
                    bundle.case_id,
                    primary.title,
                    primary.key,
                    primary.glyph,
                    f"{primary.confidence:.6f}",
                    f"{primary.latency_ms:.3f}",
                    bundle.all_agree,
                ]
            )
        return case_dir
