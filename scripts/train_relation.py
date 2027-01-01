"""Train a small placement MLP on simulated baseline / superscript / subscript boxes."""
import json
from pathlib import Path
import sys

import numpy as np
import torch
from torch import nn

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from mathassistant.relation import WEIGHTS, ROLES, features


def sample(n, seed):
    rng = np.random.default_rng(seed)
    labels = rng.choice(3, size=n, p=(.55, .225, .225))
    pairs = []
    for role in labels:
        h = rng.uniform(52, 145)
        width = h * rng.uniform(.3, 1.15)
        ref = [0., -h/2, width, h/2]
        if role == 0:
            center = rng.normal(0., .105)
            height = rng.uniform(.54, 1.35)
            gap = rng.uniform(.02, .80)
        else:
            center = rng.normal(-.53 if role == 1 else .53, .125)
            height = rng.uniform(.27, .82)
            gap = rng.uniform(-.12, .55)
        x = width + gap*h
        box = [x, (center-height/2)*h, x+height*h*.65, (center+height/2)*h]
        pairs.append(features(ref, box))
    return torch.tensor(pairs, dtype=torch.float32), torch.tensor(labels, dtype=torch.long)


def main():
    torch.set_num_threads(2)
    torch.manual_seed(42)
    x,y = sample(18000, 42)
    vx,vy = sample(3000, 43)
    net = nn.Sequential(nn.Linear(3,16), nn.Tanh(), nn.Linear(16,3))
    opt = torch.optim.AdamW(net.parameters(), lr=.015)
    for _ in range(18):
        for idx in torch.randperm(len(y)).split(256):
            loss = nn.functional.cross_entropy(net(x[idx]), y[idx])
            opt.zero_grad()
            loss.backward()
            opt.step()
    with torch.no_grad():
        rate = (net(vx).argmax(1) == vy).float().mean().item()
    payload = dict(roles=ROLES, training="synthetic geometry only", seed=42,
                   train_size=len(x), validation_size=len(vx), synthetic_val_accuracy=rate)
    payload.update({k: t.detach().tolist() for k,t in zip(("w1","b1","w2","b2"), net.parameters())})
    WEIGHTS.write_text(json.dumps(payload, indent=2), encoding="utf8")
    print(f"Synthetic geometry validation {rate:.2%}, saved {WEIGHTS}")


if __name__ == "__main__":
    main()
