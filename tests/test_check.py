import pytest
from fastapi.testclient import TestClient

from sudoku_checker.main import app

client = TestClient(app)


def blank_board() -> list[list[int]]:
    return [[0] * 9 for _ in range(9)]


def photo_board() -> list[list[int]]:
    return [
        list(map(int, row))
        for row in (
            "124697835",
            "569348172",
            "837125964",
            "456781329",
            "283954617",
            "791236458",
            "375469281",
            "648512793",
            "912873546",
        )
    ]


def test_completed_photo_board():
    response = client.post("/api/check", json={"board": photo_board()})
    assert response.status_code == 200
    assert response.json() == {"status": "correct", "conflicts": []}


@pytest.mark.parametrize(
    ("group", "second_cell"),
    [("row", (0, 3)), ("column", (3, 0)), ("box", (1, 1))],
)
def test_duplicate_cells_in_each_group(group, second_cell):
    board = blank_board()
    row, column = second_cell
    board[0][0] = board[row][column] = 4
    response = client.post("/api/check", json={"board": board})
    assert response.status_code == 200
    assert response.json() == {
        "status": "conflicts",
        "conflicts": [
            {"group": group, "index": 0, "digit": 4, "cells": [[0, 0], [row, column]]}
        ],
    }


def test_partial_board_can_be_completed():
    board = photo_board()
    board[0] = [0] * 9
    response = client.post("/api/check", json={"board": board})
    assert response.status_code == 200
    assert response.json() == {"status": "solvable", "conflicts": []}


def test_empty_board_can_be_completed():
    response = client.post("/api/check", json={"board": blank_board()})
    assert response.status_code == 200
    assert response.json() == {"status": "solvable", "conflicts": []}


def test_partial_board_without_duplicates_can_be_unsolvable():
    board = blank_board()
    board[0] = [1, 2, 3, 4, 5, 6, 7, 8, 0]
    board[3][8] = 9
    response = client.post("/api/check", json={"board": board})
    assert response.status_code == 200
    assert response.json() == {"status": "unsolvable", "conflicts": []}


@pytest.mark.parametrize("invalid_digit", [-1, 10, "5", True, 5.0, None])
def test_bad_cell_is_rejected(invalid_digit):
    board: list[list[object]] = [[0] * 9 for _ in range(9)]
    board[0][0] = invalid_digit
    assert client.post("/api/check", json={"board": board}).status_code == 422


def test_wrong_board_shape_is_rejected():
    for board in (blank_board()[:8], [[0] * 8 for _ in range(9)]):
        assert client.post("/api/check", json={"board": board}).status_code == 422
