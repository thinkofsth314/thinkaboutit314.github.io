"""Three deliberately different baselines for 28×28 grayscale symbols."""

from __future__ import annotations

import torch
from torch import nn


class MLP(nn.Module):
    """Flatten pixels → two hidden layers. Spatial structure is discarded."""

    def __init__(self, num_classes: int, hidden: tuple[int, int] = (512, 256), dropout: float = 0.2):
        super().__init__()
        self.net = nn.Sequential(
            nn.Flatten(),
            nn.Linear(28 * 28, hidden[0]),
            nn.ReLU(inplace=True),
            nn.Dropout(dropout),
            nn.Linear(hidden[0], hidden[1]),
            nn.ReLU(inplace=True),
            nn.Dropout(dropout),
            nn.Linear(hidden[1], num_classes),
        )

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        return self.net(x)


class SmallCNN(nn.Module):
    """A compact convolutional feature extractor (~0.15M parameters).

    Conv blocks share weights across positions; pooling gives small local
    shifts some tolerance. The same class is used for plain and augmented
    training so that the comparison isolates the training recipe.
    """

    def __init__(self, num_classes: int, dropout: float = 0.15):
        super().__init__()
        self.features = nn.Sequential(
            nn.Conv2d(1, 32, kernel_size=3, padding=1, bias=False),
            nn.BatchNorm2d(32),
            nn.ReLU(inplace=True),
            nn.Conv2d(32, 32, kernel_size=3, padding=1, bias=False),
            nn.BatchNorm2d(32),
            nn.ReLU(inplace=True),
            nn.MaxPool2d(2),  # 28 → 14
            nn.Conv2d(32, 64, kernel_size=3, padding=1, bias=False),
            nn.BatchNorm2d(64),
            nn.ReLU(inplace=True),
            nn.Conv2d(64, 64, kernel_size=3, padding=1, bias=False),
            nn.BatchNorm2d(64),
            nn.ReLU(inplace=True),
            nn.MaxPool2d(2),  # 14 → 7
            nn.AdaptiveAvgPool2d((3, 3)),
            nn.Flatten(),
        )
        self.classifier = nn.Sequential(
            nn.Dropout(dropout),
            nn.Linear(64 * 3 * 3, 128),
            nn.ReLU(inplace=True),
            nn.Dropout(dropout / 2),
            nn.Linear(128, num_classes),
        )

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        return self.classifier(self.features(x))


MODEL_TYPES = {
    "mlp": lambda n: MLP(n),
    "small_cnn": lambda n: SmallCNN(n),
}


def build_model(model_type: str, num_classes: int) -> nn.Module:
    if model_type not in MODEL_TYPES:
        raise ValueError(f"未知 model_type {model_type!r}，可选：{list(MODEL_TYPES)}")
    return MODEL_TYPES[model_type](num_classes)


def count_parameters(model: nn.Module) -> int:
    return sum(p.numel() for p in model.parameters() if p.requires_grad)
