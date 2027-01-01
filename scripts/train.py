"""Train MLP / SmallCNN / AugCNN under a shared protocol.

Examples
--------
python scripts/train.py --experiment all --profile core16 --epochs 24 --seed 42
python scripts/train.py --experiment cnn_aug --profile core16 --epochs 24

Design notes
------------
* mlp and cnn see the raw canonical images.
* cnn_aug uses the SAME network as cnn, but random differentiable affine
  augmentation during training only. At test time all models are deterministic.
* Validation accuracy picks the best epoch. The test split is NOT touched here.
"""

from __future__ import annotations

import argparse
import json
import os
import random
import sys
import time
from datetime import datetime
from pathlib import Path

import numpy as np
import torch
import torch.nn.functional as F
from torch import nn

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from mathassistant.inference import EXPERIMENTS, SCHEMA_VERSION  # noqa: E402
from mathassistant.models import build_model, count_parameters  # noqa: E402
from mathassistant.taxonomy import PROFILES, get_classes  # noqa: E402


def seed_everything(seed: int) -> None:
    random.seed(seed)
    np.random.seed(seed)
    torch.manual_seed(seed)
    torch.use_deterministic_algorithms(True, warn_only=True)


def augment_affine(x: torch.Tensor, gen: torch.Generator, cfg: dict) -> torch.Tensor:
    """Per-sample random rotation / scale / shear / translation on [N,1,28,28]."""
    n = x.shape[0]
    device = x.device

    def uniform(low: float, high: float) -> torch.Tensor:
        return torch.empty(n, device=device).uniform_(low, high, generator=gen)

    angle = uniform(-cfg["max_angle_deg"], cfg["max_angle_deg"]) * (torch.pi / 180.0)
    shear = uniform(-cfg["max_shear_deg"], cfg["max_shear_deg"]) * (torch.pi / 180.0)
    scale = torch.exp(uniform(np.log(cfg["min_scale"]), np.log(cfg["max_scale"])))
    tx = uniform(-cfg["max_translate"], cfg["max_translate"])
    ty = uniform(-cfg["max_translate"], cfg["max_translate"])
    cos, sin = torch.cos(angle), torch.sin(angle)
    # Rotation matrix times horizontal shear matrix, then scale.
    a = cos * scale
    b = (cos * torch.tan(shear) - sin) * scale
    c = sin * scale
    d = (sin * torch.tan(shear) + cos) * scale
    theta = torch.zeros(n, 2, 3, device=device)
    theta[:, 0, 0], theta[:, 0, 1], theta[:, 0, 2] = a, b, tx
    theta[:, 1, 0], theta[:, 1, 1], theta[:, 1, 2] = c, d, ty
    grid = F.affine_grid(theta, list(x.shape), align_corners=False)
    return F.grid_sample(x, grid, mode="bilinear", padding_mode="zeros", align_corners=False)


@torch.inference_mode()
def evaluate_accuracy(model: nn.Module, images: np.ndarray, labels: np.ndarray, mean: float, std: float, batch_size: int = 256) -> float:
    model.eval()
    correct = 0
    for start in range(0, len(images), batch_size):
        xb = torch.from_numpy(images[start : start + batch_size].astype(np.float32) / 255.0).unsqueeze(1)
        xb = (xb - mean) / std
        yb = torch.from_numpy(labels[start : start + batch_size].astype(np.int64))
        correct += int((model(xb).argmax(dim=1) == yb).sum().item())
    return correct / max(1, len(images))


def train_one(args: argparse.Namespace) -> dict:
    if args.experiment not in EXPERIMENTS:
        raise ValueError(f"未知实验 {args.experiment}")
    spec = EXPERIMENTS[args.experiment]
    exp = args.experiment
    seed_everything(args.seed)
    torch.set_num_threads(max(1, args.threads))
    data = np.load(args.data)
    train_x, train_y = data["train_images"], data["train_labels"].astype(np.int64)
    val_x, val_y = data["val_images"], data["val_labels"].astype(np.int64)
    n_classes = len(get_classes(args.profile))
    if train_x.ndim != 3 or train_x.shape[1:] != (28, 28):
        raise ValueError(f"训练数据形状不合约定：{train_x.shape}")
    if train_y.min() < 0 or train_y.max() >= n_classes:
        raise ValueError("标签超出 profile 范围，检查 prepare_data 与 profile 是否一致")
    mean = float(train_x.astype(np.float32).mean() / 255.0)
    std = float(train_x.astype(np.float32).std() / 255.0)
    model = build_model(spec["model_type"], n_classes)
    if args.from_math90:
        if args.profile != "math165":
            raise ValueError("--from-math90 only supports math165")
        old = torch.load(ROOT / "models_math90" / spec["filename"], map_location="cpu", weights_only=True)
        if old["class_keys"] != [s.key for s in get_classes(args.profile)[:90]] or old["experiment"] != exp:
            raise ValueError("Incompatible math90 checkpoint")
        # Reuse features and the original 90 classifier rows. Keep new rows randomized.
        state = model.state_dict()
        for key, src in old["state_dict"].items():
            dst = state[key]
            if src.shape == dst.shape:
                dst.copy_(src)
            elif src.shape[0]==90 and dst.shape[0]==n_classes and src.shape[1:]==dst.shape[1:]:
                dst[:90].copy_(src)
            else:
                raise ValueError("Incompatible shape for "+key)
        model.load_state_dict(state)
    if args.channels_last and exp in ("cnn", "cnn_aug"):
        model = model.to(memory_format=torch.channels_last)
    parameters = list(model.parameters())
    if args.from_math90:
        # Faster updates for the expanded output layer.
        parameters = [{"params": parameters[:-2]}, {"params": parameters[-2:], "lr": args.lr * 3}]
    optimizer = torch.optim.AdamW(parameters, lr=args.lr, weight_decay=args.weight_decay)
    scheduler = torch.optim.lr_scheduler.CosineAnnealingLR(optimizer, T_max=args.epochs, eta_min=args.lr * 0.01)
    criterion = nn.CrossEntropyLoss()
    aug_cfg = {
        "max_angle_deg": args.max_angle,
        "max_shear_deg": args.max_shear,
        "max_translate": args.max_translate,
        "min_scale": args.min_scale,
        "max_scale": args.max_scale,
    }
    use_aug = exp == "cnn_aug"
    gen = torch.Generator().manual_seed(args.seed + 991)
    rng = np.random.default_rng(args.seed + 17)
    best_acc, best_epoch, best_state = -1.0, 0, None
    history = []
    t_start = time.time()
    print(
        f"[{exp}] {spec['title']} | params={count_parameters(model):,} | train={len(train_y)} val={len(val_y)} | "
        f"mean={mean:.4f} std={std:.4f} | augmentation={use_aug}",
        flush=True,
    )
    for epoch in range(1, args.epochs + 1):
        model.train()
        order = rng.permutation(len(train_y))
        total_loss, seen, correct = 0.0, 0, 0
        t_epoch = time.time()
        for start in range(0, len(order), args.batch_size):
            idx = order[start : start + args.batch_size]
            xb = torch.from_numpy(train_x[idx].astype(np.float32) / 255.0).unsqueeze(1)
            yb = torch.from_numpy(train_y[idx])
            if use_aug:
                xb = augment_affine(xb, gen, aug_cfg)
                # Mild random erasing: teaches recovery from breaks in a stroke.
                if args.erasing_prob > 0:
                    for j in range(xb.shape[0]):
                        if torch.rand(1, generator=gen).item() < args.erasing_prob:
                            eh = int(torch.randint(2, 6, (1,), generator=gen).item())
                            ew = int(torch.randint(2, 6, (1,), generator=gen).item())
                            ey = int(torch.randint(0, 28 - eh + 1, (1,), generator=gen).item())
                            ex = int(torch.randint(0, 28 - ew + 1, (1,), generator=gen).item())
                            xb[j, :, ey : ey + eh, ex : ex + ew] = 0.0
            xb = (xb - mean) / std
            optimizer.zero_grad(set_to_none=True)
            logits = model(xb)
            loss = criterion(logits, yb)
            loss.backward()
            optimizer.step()
            total_loss += float(loss.item()) * len(idx)
            seen += len(idx)
            correct += int((logits.detach().argmax(dim=1) == yb).sum().item())
        scheduler.step()
        val_acc = evaluate_accuracy(model, val_x, val_y, mean, std)
        row = {
            "epoch": epoch,
            "train_loss": round(total_loss / max(1, seen), 6),
            "train_acc": round(correct / max(1, seen), 6),
            "val_acc": round(val_acc, 6),
            "lr": optimizer.param_groups[0]["lr"],
            "seconds": round(time.time() - t_epoch, 2),
        }
        history.append(row)
        improved = val_acc > best_acc
        if improved:
            best_acc, best_epoch = val_acc, epoch
            best_state = {k: v.detach().cpu().clone() for k, v in model.state_dict().items()}
        print(
            f"  epoch {epoch:02d}/{args.epochs} loss={row['train_loss']:.4f} train={row['train_acc']*100:.2f}% "
            f"val={val_acc*100:.2f}% {'*' if improved else ''} ({row['seconds']:.1f}s)",
            flush=True,
        )
        if args.patience > 0 and epoch - best_epoch >= args.patience and epoch >= args.min_epochs:
            print(f"  early stop: no val improvement for {args.patience} epochs", flush=True)
            break
    if best_state is None:
        raise RuntimeError("训练未产生可用权重")
    model.load_state_dict(best_state)
    out_dir = Path(args.output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    ckpt_path = out_dir / spec["filename"]
    payload = {
        "schema_version": SCHEMA_VERSION,
        "experiment": exp,
        "model_type": spec["model_type"],
        "class_keys": [s.key for s in get_classes(args.profile)],
        "profile": args.profile,
        "input": {"shape": [1, 28, 28], "mean": mean, "std": std, "canvas": 28, "content": 20},
        "trained_at": datetime.now().astimezone().isoformat(timespec="seconds"),
        "train_size": int(len(train_y)),
        "val_size": int(len(val_y)),
        "training": {
            "seed": args.seed,
            "channels_last": args.channels_last and exp in ("cnn", "cnn_aug"),
            "threads": args.threads,
            "initialized_from": "math90" if args.from_math90 else None,
            "head_lr_multiplier": 3 if args.from_math90 else 1,
            "epochs_requested": args.epochs,
            "epochs_run": len(history),
            "best_epoch": best_epoch,
            "best_val_acc": round(best_acc, 6),
            "batch_size": args.batch_size,
            "optimizer": "AdamW",
            "lr": args.lr,
            "weight_decay": args.weight_decay,
            "scheduler": "CosineAnnealingLR",
            "augmentation": aug_cfg if use_aug else None,
            "erasing_prob": args.erasing_prob if use_aug else 0.0,
            "label_smoothing": 0.0,
            "seconds": round(time.time() - t_start, 2),
            "torch_version": str(torch.__version__),
            "data_file": str(Path(args.data).name),
        },
        "state_dict": best_state,
    }
    torch.save(payload, ckpt_path)
    log_dir = ROOT / "artifacts" / "training"
    log_dir.mkdir(parents=True, exist_ok=True)
    log_path = log_dir / f"{args.profile}_{exp}_history.json"
    log_path.write_text(
        json.dumps({"experiment": exp, "profile": args.profile, "seed": args.seed, "history": history, "best_epoch": best_epoch, "best_val_acc": best_acc}, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    print(f"[{exp}] saved {ckpt_path} | best val={best_acc*100:.2f}% @ epoch {best_epoch} | total {time.time()-t_start:.1f}s", flush=True)
    return payload["training"]


def main() -> None:
    parser = argparse.ArgumentParser(description="Train one or all three MathScribe models")
    parser.add_argument("--experiment", choices=[*EXPERIMENTS.keys(), "all"], default="all")
    parser.add_argument("--profile", choices=list(PROFILES), default="public15")
    parser.add_argument("--data", default=None, help="默认 data/processed/<profile>/dataset.npz")
    parser.add_argument("--output-dir", default=None)
    parser.add_argument("--epochs", type=int, default=24)
    parser.add_argument("--from-math90", action="store_true", help="Initialize math165 using matching math90 weights")
    parser.add_argument("--channels-last", action="store_true", help="Use channels-last CNN weights for CPU convolutions")
    parser.add_argument("--batch-size", type=int, default=128)
    parser.add_argument("--lr", type=float, default=1e-3)
    parser.add_argument("--weight-decay", type=float, default=1e-4)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--threads", type=int, default=max(1, min(8, os.cpu_count() or 1)))
    parser.add_argument("--patience", type=int, default=7, help="验证集早停耐心；0 表示关闭")
    parser.add_argument("--min-epochs", type=int, default=18)
    parser.add_argument("--max-angle", type=float, default=12.0)
    parser.add_argument("--max-shear", type=float, default=8.0)
    parser.add_argument("--max-translate", type=float, default=0.10)
    parser.add_argument("--min-scale", type=float, default=0.88)
    parser.add_argument("--max-scale", type=float, default=1.12)
    parser.add_argument("--erasing-prob", type=float, default=0.15)
    args = parser.parse_args()
    if args.output_dir is None:
        args.output_dir = str(ROOT / ("models_"+args.profile if args.profile in ("math90","math165","math170") else "models"))
    if args.data is None:
        args.data = str(ROOT / "data" / "processed" / args.profile / "dataset.npz")
    if not Path(args.data).is_file():
        raise SystemExit(f"找不到 {args.data}，请先运行 scripts/prepare_data.py")
    experiments = list(EXPERIMENTS) if args.experiment == "all" else [args.experiment]
    for exp in experiments:
        args.experiment = exp
        train_one(args)


if __name__ == "__main__":
    main()
