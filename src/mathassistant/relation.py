"""Placement of a new symbol relative to the last baseline anchor."""
from functools import lru_cache
from pathlib import Path
import json

import numpy as np

ROLES = ("base", "sup", "sub")
WEIGHTS = Path(__file__).with_name("assets") / "relation.json"


def features(anchor, box):
    left, top, right, bottom = anchor
    x0, y0, x1, y1 = box
    h = max(1, bottom - top)
    return [((y0 + y1) - (top + bottom)) / (2*h),
            (y1-y0) / h, (x0-right) / h]


@lru_cache(maxsize=1)
def parameters():
    data = json.loads(WEIGHTS.read_text(encoding="utf8"))
    if data["roles"] != list(ROLES):
        raise ValueError("空间关系标签顺序错误")
    return [np.asarray(data[k]) for k in ("w1", "b1", "w2", "b2")]


def placement(anchor, box):
    if anchor is None:
        return "base", [1., 0., 0.]
    w1, b1, w2, b2 = parameters()
    x = np.clip(features(anchor, box), [-1.8, .02, -.4], [1.8, 2., 1.])
    logits = np.tanh(x @ w1.T + b1) @ w2.T + b2
    scores = np.exp(logits - np.max(logits))
    return ROLES[int(scores.argmax())], (scores/scores.sum()).tolist()

