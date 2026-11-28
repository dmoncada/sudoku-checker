"""Train embedded digit weights from Keras MNIST and synthetic printed glyphs.

Run from the project root:
    uv run python -m scripts.train_digits /path/to/mnist.npz
"""

import argparse
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

from sudoku_checker.digits import MODEL_FILE, classify_digits, normalize_digit


def printed_examples(rng: np.random.Generator) -> tuple[np.ndarray, np.ndarray]:
    images, labels = [], []
    for digit in range(1, 10):
        for index in range(1400):
            glyph = np.zeros((72, 72), dtype=np.uint8)
            if index % 2:
                font = int(rng.integers(8))
                scale = float(rng.uniform(0.9, 1.6))
                thickness = int(rng.integers(1, 5))
                cv2.putText(
                    glyph,
                    str(digit),
                    (14, 55),
                    font,
                    scale,
                    255,
                    thickness,
                    cv2.LINE_AA,
                )
            else:
                rendered = Image.new("L", (72, 72))
                face = ImageFont.load_default(size=int(rng.integers(38, 60)))
                ImageDraw.Draw(rendered).text(
                    (36, 36),
                    str(digit),
                    255,
                    font=face,
                    anchor="mm",
                    stroke_width=int(rng.integers(3)),
                )
                glyph = np.asarray(rendered)
            transform = cv2.getRotationMatrix2D(
                (36, 36), float(rng.uniform(-12, 12)), 1
            )
            glyph = np.asarray(
                cv2.warpAffine(glyph, transform, (72, 72)), dtype=np.uint8
            )
            images.append(normalize_digit(glyph))
            labels.append(digit)
    return np.asarray(images), np.asarray(labels)


def train(data: Path) -> None:
    rng = np.random.default_rng(43)
    with np.load(data, allow_pickle=False) as mnist:
        mask = mnist["y_train"] != 0
        images = np.asarray(
            [normalize_digit(image) for image in mnist["x_train"][mask]]
        )
        labels = mnist["y_train"][mask]
        test_mask = mnist["y_test"] != 0
        test_images = [normalize_digit(image) for image in mnist["x_test"][test_mask]]
        test_labels = mnist["y_test"][test_mask]

    printed, printed_labels = printed_examples(rng)
    images = np.concatenate((images, printed)).reshape(-1, 784).astype(np.float32) / 255
    labels = np.concatenate((labels, printed_labels)) - 1
    parameters = [
        rng.normal(0, np.sqrt(2 / 784), (784, 128)).astype(np.float32),
        np.zeros(128, dtype=np.float32),
        rng.normal(0, np.sqrt(2 / 128), (128, 9)).astype(np.float32),
        np.zeros(9, dtype=np.float32),
    ]
    moments = [np.zeros_like(parameter) for parameter in parameters]
    variances = [np.zeros_like(parameter) for parameter in parameters]
    w1, b1, w2, b2 = parameters
    step = 0
    for epoch in range(16):
        order = rng.permutation(len(images))
        for start in range(0, len(order), 256):
            sample = order[start : start + 256]
            inputs = images[sample]
            hidden = np.maximum(inputs @ w1 + b1, 0)
            logits = hidden @ w2 + b2
            residual = np.exp(logits - logits.max(axis=1, keepdims=True))
            residual /= residual.sum(axis=1, keepdims=True)
            residual[np.arange(len(sample)), labels[sample]] -= 1
            residual /= len(sample)
            hidden_residual = (residual @ w2.T) * (hidden > 0)
            gradients = (
                inputs.T @ hidden_residual,
                hidden_residual.sum(axis=0),
                hidden.T @ residual,
                residual.sum(axis=0),
            )
            step += 1
            for parameter, moment, variance, gradient in zip(
                parameters, moments, variances, gradients, strict=True
            ):
                moment *= 0.9
                moment += 0.1 * gradient
                variance *= 0.999
                variance += 0.001 * gradient**2
                rate = 0.001 * (0.5 ** (epoch // 6))
                parameter -= (
                    rate
                    * (moment / (1 - 0.9**step))
                    / (np.sqrt(variance / (1 - 0.999**step)) + 1e-8)
                )
    np.savez_compressed(MODEL_FILE, w1=w1, b1=b1, w2=w2, b2=b2)
    predictions = classify_digits(test_images).argmax(axis=1) + 1
    print(f"MNIST digits 1–9 test accuracy: {(predictions == test_labels).mean():.1%}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mnist", type=Path)
    train(parser.parse_args().mnist)
