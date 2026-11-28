import json
from io import BytesIO
from pathlib import Path

import cv2
import numpy as np
import pytest
from fastapi.testclient import TestClient
from PIL import Image, ImageEnhance

from sudoku_checker.main import app

client = TestClient(app)
PHOTO = Path(__file__).resolve().parents[1] / "sudoku.jpg"
EXPECTED = [
    "124697835",
    "569348172",
    "837125964",
    "456781329",
    "283954617",
    "791236458",
    "375469281",
    "648512793",
    "912873546",
]


def png(image: np.ndarray) -> bytes:
    return cv2.imencode(".png", image)[1].tobytes()


def recognize(image: bytes, corners: list[list[float]] | None = None):
    data = {"corners": json.dumps(corners)} if corners is not None else None
    return client.post(
        "/api/recognize", data=data, files={"image": ("board.png", image)}
    )


@pytest.mark.parametrize(
    "variant,max_errors", [("original", 3), ("rotated", 3), ("low contrast", 4)]
)
def test_photo_accuracy_and_review_flags(variant, max_errors):
    if variant == "original":
        data = PHOTO.read_bytes()
    else:
        with Image.open(PHOTO) as photo:
            photo.thumbnail((1400, 1400))
            if variant == "rotated":
                modified = photo.rotate(12, expand=True, fillcolor=(230, 230, 230))
            else:
                modified = ImageEnhance.Contrast(photo).enhance(0.65)
            buffer = BytesIO()
            modified.save(buffer, "PNG")
            data = buffer.getvalue()
    response = client.post("/api/recognize", files={"image": ("sudoku", data)})
    assert response.status_code == 200
    result = response.json()
    wrong = {
        (row, column)
        for row, digits in enumerate(result["board"])
        for column, digit in enumerate(digits)
        if digit != int(EXPECTED[row][column])
    }
    assert len(wrong) <= max_errors
    assert wrong.issubset(map(tuple, result["uncertain"]))
    assert result["image"].startswith("data:image/jpeg;base64,")
    assert len(result["x_lines"]) == len(result["y_lines"]) == 10


@pytest.mark.parametrize("perspective", [False, True])
def test_sparse_printed_board_with_blank_cells(perspective):
    image = np.full((800, 800), 247, dtype=np.uint8)
    expected = [[0] * 9 for _ in range(9)]
    for index in range(10):
        position = 40 + index * 80
        thickness = 5 if index % 3 == 0 else 2
        cv2.line(image, (position, 40), (position, 760), 20, thickness)
        cv2.line(image, (40, position), (760, position), 20, thickness)
    for index in range(9):
        row, column, digit = index, (index * 2) % 9, index + 1
        expected[row][column] = digit
        cv2.putText(
            image,
            str(digit),
            (62 + column * 80, 100 + row * 80),
            cv2.FONT_HERSHEY_SIMPLEX,
            1.7,
            30,
            3,
            cv2.LINE_AA,
        )
    if perspective:
        source = np.asarray([(0, 0), (799, 0), (799, 799), (0, 799)], dtype=np.float32)
        target = np.asarray(
            [(80, 10), (765, 78), (798, 744), (6, 790)], dtype=np.float32
        )
        image = np.asarray(
            cv2.warpPerspective(
                image,
                cv2.getPerspectiveTransform(source, target),
                (800, 800),
                borderValue=245,
            ),
            dtype=np.uint8,
        )
        image = (image * np.linspace(0.60, 1, 800)).astype(np.uint8)
    response = recognize(png(image))
    assert response.status_code == 200
    assert response.json()["board"] == expected


def test_missing_grid_offers_manual_corners():
    sample = np.full((400, 400), 242, dtype=np.uint8)
    cv2.putText(
        sample, "7", (31, 58), cv2.FONT_HERSHEY_SIMPLEX, 0.9, 38, 2, cv2.LINE_AA
    )
    image = png(sample)
    response = recognize(image)
    assert response.status_code == 422
    assert response.json()["detail"]["code"] == "grid_not_found"

    manual = recognize(image, [[0.04, 0.04], [0.96, 0.04], [0.96, 0.96], [0.04, 0.96]])
    assert manual.status_code == 200
    assert manual.json()["board"][0][0] == 7
    assert sum(bool(digit) for row in manual.json()["board"] for digit in row) == 1


def test_invalid_photo_and_corners():
    assert recognize(b"not an image").status_code == 422
    repeated = [[0.5, 0.5]] * 4
    assert (
        recognize(png(np.full((200, 200), 255, dtype=np.uint8)), repeated).status_code
        == 422
    )
