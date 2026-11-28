from typing import Annotated

from fastapi import APIRouter, Form, HTTPException, UploadFile
from pydantic import TypeAdapter, ValidationError

from sudoku_checker.recognition import (
    UPLOAD_LIMIT,
    Corners,
    GridNotFound,
    RecognitionError,
    RecognitionResult,
    recognize_board,
)

router = APIRouter(prefix="/api")
corner_adapter = TypeAdapter(Corners)


@router.post("/recognize")
def recognize(
    image: UploadFile, corners: Annotated[str | None, Form()] = None
) -> RecognitionResult:
    upload = image.file.read(UPLOAD_LIMIT + 1)
    if len(upload) > UPLOAD_LIMIT:
        raise HTTPException(413, "Choose an image up to 10 MiB.")
    try:
        points = corner_adapter.validate_json(corners) if corners is not None else None
    except ValidationError as exc:
        raise HTTPException(422, "Provide four normalized corner coordinates.") from exc
    try:
        return recognize_board(upload, points)
    except GridNotFound as exc:
        raise HTTPException(
            422, {"code": "grid_not_found", "message": str(exc)}
        ) from exc
    except RecognitionError as exc:
        raise HTTPException(422, str(exc)) from exc
