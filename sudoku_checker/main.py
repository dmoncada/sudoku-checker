from pathlib import Path

from fastapi import FastAPI

from sudoku_checker.board import BoardRequest, CheckResult, check_board
from sudoku_checker.photo_api import router as photo_router

app = FastAPI(title="Sudoku Checker")
app.include_router(photo_router)


@app.get("/api/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.post("/api/check")
def check(request: BoardRequest) -> CheckResult:
    return check_board(request.board)


frontend = Path(__file__).resolve().parents[1] / "web" / "dist"
if (frontend / "index.html").is_file():
    app.frontend("/", directory=frontend, fallback=None)
