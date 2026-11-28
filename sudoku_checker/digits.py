from functools import cache
from pathlib import Path

import cv2
import numpy as np
from numpy.typing import NDArray

Gray = NDArray[np.uint8]
MODEL_FILE = Path(__file__).with_name("digit_model.npz")


def normalize_digit(ink: Gray) -> Gray:
    """Scale visible ink to 22 pixels on its longer side and center it."""
    ys, xs = np.nonzero(ink)
    canvas = np.zeros((28, 28), dtype=np.uint8)
    if not xs.size:
        return canvas
    crop = ink[ys.min() : ys.max() + 1, xs.min() : xs.max() + 1]
    height, width = crop.shape
    scale = 22 / max(height, width)
    w, h = max(1, round(width * scale)), max(1, round(height * scale))
    x, y = (28 - w) // 2, (28 - h) // 2
    interpolation = cv2.INTER_AREA if scale < 1 else cv2.INTER_LINEAR
    canvas[y : y + h, x : x + w] = cv2.resize(crop, (w, h), interpolation=interpolation)
    return canvas


@cache
def model() -> tuple[NDArray[np.float32], ...]:
    with np.load(MODEL_FILE, allow_pickle=False) as weights:
        return tuple(weights[key] for key in ("w1", "b1", "w2", "b2"))


def classify_digits(images: list[Gray]) -> NDArray[np.float32]:
    w1, b1, w2, b2 = model()
    inputs = np.asarray(images, dtype=np.float32).reshape(-1, 784) / 255
    logits = np.maximum(inputs @ w1 + b1, 0) @ w2 + b2
    scores = np.exp((logits - logits.max(axis=1, keepdims=True)) / 1.5)
    return scores / scores.sum(axis=1, keepdims=True)
