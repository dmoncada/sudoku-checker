import base64
from io import BytesIO
from typing import Annotated, cast

import cv2
import numpy as np
from numpy.typing import NDArray
from PIL import Image, ImageOps, UnidentifiedImageError
from pydantic import BaseModel, Field

from sudoku_checker.board import SIZE, Board, Cell
from sudoku_checker.digits import Gray, classify_digits, normalize_digit

WARP_SIZE = 720
MAX_PIXELS = 25_000_000
UPLOAD_LIMIT = 10 * 1024 * 1024
REVIEW_SCORE = 0.92

Coordinate = Annotated[float, Field(ge=0, le=1)]
Point = tuple[Coordinate, Coordinate]
Corners = tuple[Point, Point, Point, Point]


class RecognitionError(ValueError):
    """The upload cannot be read as a Sudoku photo."""


class GridNotFound(RecognitionError):
    """Automatic detection found no qualifying grid."""


class RecognitionResult(BaseModel):
    board: Board
    uncertain: list[Cell]
    image: str
    x_lines: list[int]
    y_lines: list[int]
    image_size: int = WARP_SIZE


def load_photo(upload: bytes) -> Gray:
    try:
        with Image.open(BytesIO(upload), formats=["JPEG", "PNG"]) as image:
            if image.width * image.height > MAX_PIXELS:
                raise RecognitionError("Use a photo with at most 25 megapixels.")
            oriented = ImageOps.exif_transpose(image)
            if min(oriented.size) < 100:
                raise RecognitionError("Use a photo at least 100 pixels wide and tall.")
            oriented.thumbnail((1800, 1800))
            return np.asarray(oriented.convert("L"))
    except Image.DecompressionBombError as exc:
        raise RecognitionError("Use a photo with at most 25 megapixels.") from exc
    except (UnidentifiedImageError, OSError, SyntaxError) as exc:
        raise RecognitionError("Upload a readable JPEG or PNG photo.") from exc


def dark_lines(image: Gray) -> Gray:
    mask = cv2.adaptiveThreshold(
        cv2.GaussianBlur(image, (5, 5), 0),
        255,
        cv2.ADAPTIVE_THRESH_GAUSSIAN_C,
        cv2.THRESH_BINARY_INV,
        31,
        9,
    )
    return cast(Gray, mask)


def warp_grid(image: Gray, points: NDArray[np.float32]) -> Gray:
    end = WARP_SIZE - 1
    target = np.asarray([(0, 0), (end, 0), (end, end), (0, end)], dtype=np.float32)
    transform = cv2.getPerspectiveTransform(points, target)
    return cast(Gray, cv2.warpPerspective(image, transform, (WARP_SIZE, WARP_SIZE)))


def grid_lines(mask: Gray, vertical: bool) -> tuple[list[int], float]:
    length = WARP_SIZE // 5
    kernel = cv2.getStructuringElement(
        cv2.MORPH_RECT, (1, length) if vertical else (length, 1)
    )
    long_lines = cv2.morphologyEx(mask, cv2.MORPH_OPEN, kernel)
    projection = long_lines.mean(axis=0 if vertical else 1) / 255
    lines = [0]
    evidence = []
    for index in range(1, SIZE):
        expected = index * WARP_SIZE // SIZE
        start, stop = expected - 22, expected + 23
        window = projection[start:stop]
        peak = float(window.max())
        # A thick grid line can have several equally strong adjacent pixels.
        if peak >= 0.32:
            expected = start + int(
                np.median(np.flatnonzero(window >= max(peak * 0.9, 0.32)))
            )
        lines.append(expected)
        evidence.append(peak)
    lines.append(WARP_SIZE)
    return lines, float(np.mean(evidence)) if min(evidence) >= 0.32 else 0.0


def ordered_points(points: NDArray[np.float32]) -> NDArray[np.float32]:
    center = points.mean(axis=0)
    angles = np.arctan2(points[:, 1] - center[1], points[:, 0] - center[0])
    ordered = points[np.argsort(angles)]
    return np.roll(ordered, -int(np.argmin(ordered.sum(axis=1))), axis=0)


def locate_grid(
    image: Gray, corners: Corners | None
) -> tuple[Gray, list[int], list[int]]:
    if corners is not None:
        height, width = image.shape
        points = np.asarray(corners, dtype=np.float32)
        points *= [width - 1, height - 1]
        if (
            not cv2.isContourConvex(points)
            or cv2.contourArea(points, oriented=True) < width * height * 0.015
        ):
            raise RecognitionError("Mark four distinct corners in clockwise order.")
        rectified = warp_grid(image, points)
        mask = dark_lines(rectified)
        return rectified, grid_lines(mask, True)[0], grid_lines(mask, False)[0]

    contours, _ = cv2.findContours(
        dark_lines(image), cv2.RETR_LIST, cv2.CHAIN_APPROX_SIMPLE
    )
    for contour in sorted(contours, key=cv2.contourArea, reverse=True)[:30]:
        if cv2.contourArea(contour) < image.size * 0.04:
            break
        polygon = cv2.approxPolyDP(contour, cv2.arcLength(contour, True) * 0.02, True)
        if len(polygon) != 4 or not cv2.isContourConvex(polygon):
            continue
        rectified = warp_grid(
            image, ordered_points(polygon.reshape(4, 2).astype(np.float32))
        )
        mask = dark_lines(rectified)
        x_lines, x_score = grid_lines(mask, True)
        y_lines, y_score = grid_lines(mask, False)
        if min(x_score, y_score) >= 0.55:
            return rectified, x_lines, y_lines
    raise GridNotFound(
        "No 9x9 grid found. Mark its four corners or choose another photo."
    )


def digit_ink(cell: Gray) -> tuple[Gray | None, bool]:
    # Estimate local paper brightness so shadows do not erase faint pencil.
    kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (25, 25))
    darkness = cv2.morphologyEx(cell, cv2.MORPH_BLACKHAT, kernel)
    threshold, _ = cv2.threshold(darkness, 0, 255, cv2.THRESH_BINARY | cv2.THRESH_OTSU)
    mask = (darkness >= max(10, threshold * 0.7)).astype(np.uint8)
    count, labels, stats, _ = cv2.connectedComponentsWithStats(mask)
    height, width = cell.shape
    best = 0
    for label in range(1, count):
        x, _y, w, h, area = stats[label]
        if h < height * 0.24 or area < 14:
            continue
        if (x == 0 or x + w == width) and h > height * 0.86:
            continue
        if best == 0 or area > stats[best, cv2.CC_STAT_AREA]:
            best = label
    if best == 0:
        return None, bool(np.count_nonzero(mask) > 65)
    ink = np.where(labels == best, darkness, 0)
    peak = float(np.percentile(darkness[labels == best], 85))
    scaled = np.minimum(ink * (255 / peak), 255).astype(np.uint8)
    return normalize_digit(scaled), peak < 24


def recognize_board(upload: bytes, corners: Corners | None = None) -> RecognitionResult:
    rectified, x_lines, y_lines = locate_grid(load_photo(upload), corners)
    board = [[0] * SIZE for _ in range(SIZE)]
    uncertain: list[Cell] = []
    images, positions = [], []
    for row in range(SIZE):
        for column in range(SIZE):
            left, right = x_lines[column : column + 2]
            top, bottom = y_lines[row : row + 2]
            padding_x = max(4, (right - left) // 9)
            padding_y = max(4, (bottom - top) // 9)
            ink, weak = digit_ink(
                rectified[
                    top + padding_y : bottom - padding_y,
                    left + padding_x : right - padding_x,
                ]
            )
            if weak:
                uncertain.append((row, column))
            if ink is not None:
                images.append(ink)
                positions.append((row, column))

    if images:
        probabilities = classify_digits(images)
        predictions = np.argmax(probabilities, axis=1)
        for index, (row, column) in enumerate(positions):
            prediction = int(predictions[index])
            board[row][column] = prediction + 1
            if probabilities[index, prediction] < REVIEW_SCORE:
                uncertain.append((row, column))

    _, encoded = cv2.imencode(".jpg", rectified, [cv2.IMWRITE_JPEG_QUALITY, 88])
    return RecognitionResult(
        board=board,
        uncertain=sorted(set(uncertain)),
        image="data:image/jpeg;base64," + base64.b64encode(encoded).decode("ascii"),
        x_lines=x_lines,
        y_lines=y_lines,
    )
