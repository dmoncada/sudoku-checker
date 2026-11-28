from typing import Annotated, Literal

from pydantic import BaseModel, Field

SIZE = 9
FULL_DIGITS = sum(1 << digit for digit in range(1, SIZE + 1))

Digit = Annotated[int, Field(strict=True, ge=0, le=9)]
Row = Annotated[list[Digit], Field(min_length=SIZE, max_length=SIZE)]
Board = Annotated[list[Row], Field(min_length=SIZE, max_length=SIZE)]
Cell = tuple[int, int]
Group = Literal["row", "column", "box"]


class BoardRequest(BaseModel):
    board: Board


class Conflict(BaseModel):
    group: Group
    index: int
    digit: int
    cells: list[Cell]


class CheckResult(BaseModel):
    status: Literal["correct", "conflicts", "solvable", "unsolvable"]
    conflicts: list[Conflict] = Field(default_factory=list)


def box_index(row: int, column: int) -> int:
    return 3 * (row // 3) + column // 3


def find_conflicts(board: Board) -> list[Conflict]:
    groups: dict[Group, list[dict[int, list[Cell]]]] = {
        group: [{} for _ in range(SIZE)] for group in ("row", "column", "box")
    }
    for row, values in enumerate(board):
        for column, digit in enumerate(values):
            if digit:
                cell = (row, column)
                groups["row"][row].setdefault(digit, []).append(cell)
                groups["column"][column].setdefault(digit, []).append(cell)
                groups["box"][box_index(row, column)].setdefault(digit, []).append(cell)

    return [
        Conflict(group=group, index=index, digit=digit, cells=cells)
        for group, units in groups.items()
        for index, digits in enumerate(units)
        for digit, cells in sorted(digits.items())
        if len(cells) > 1
    ]


def has_completion(board: Board) -> bool:
    """Search a conflict-free board without changing the caller's cells."""
    rows = [0] * SIZE
    columns = [0] * SIZE
    boxes = [0] * SIZE
    empty: list[Cell] = []

    for row, values in enumerate(board):
        for column, digit in enumerate(values):
            if digit:
                bit = 1 << digit
                rows[row] |= bit
                columns[column] |= bit
                boxes[box_index(row, column)] |= bit
            else:
                empty.append((row, column))

    def search(remaining: list[Cell]) -> bool:
        if not remaining:
            return True

        best_index = 0
        best_candidates = FULL_DIGITS
        for index, (row, column) in enumerate(remaining):
            used = rows[row] | columns[column] | boxes[box_index(row, column)]
            candidates = FULL_DIGITS & ~used
            if not candidates:
                return False
            if candidates.bit_count() < best_candidates.bit_count():
                best_index, best_candidates = index, candidates

        row, column = remaining[best_index]
        box = box_index(row, column)
        next_cells = remaining[:best_index] + remaining[best_index + 1 :]
        while best_candidates:
            bit = best_candidates & -best_candidates
            rows[row] |= bit
            columns[column] |= bit
            boxes[box] |= bit
            if search(next_cells):
                return True
            rows[row] ^= bit
            columns[column] ^= bit
            boxes[box] ^= bit
            best_candidates ^= bit
        return False

    return search(empty)


def check_board(board: Board) -> CheckResult:
    conflicts = find_conflicts(board)
    if conflicts:
        return CheckResult(status="conflicts", conflicts=conflicts)
    if all(all(row) for row in board):
        return CheckResult(status="correct")
    return CheckResult(status="solvable" if has_completion(board) else "unsolvable")
