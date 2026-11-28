import type { KeyboardEvent, SubmitEvent } from "react";
import { useRef, useState } from "react";
import type { Recognition } from "./PhotoPanel";
import { PhotoPanel } from "./PhotoPanel";

const SIZE = 9;
const EXAMPLE = [
  "124697835",
  "569348172",
  "837125964",
  "456781329",
  "283954617",
  "791236458",
  "375469281",
  "648512793",
  "912873546",
].map((row) => Array.from(row, Number));

type Conflict = {
  group: "row" | "column" | "box";
  index: number;
  digit: number;
  cells: [number, number][];
};

type CheckResult = {
  status: "correct" | "conflicts" | "solvable" | "unsolvable";
  conflicts: Conflict[];
};

const results = {
  correct: {
    title: "Correct",
    description: "Every row, column, and box contains the digits 1–9.",
  },
  conflicts: {
    title: "Conflicts found",
    description: "Review the highlighted cells for repeated digits.",
  },
  solvable: {
    title: "Solvable so far",
    description: "The current entries allow at least one completed solution.",
  },
  unsolvable: {
    title: "No solution",
    description:
      "There are no repeated digits, but these entries prevent any valid completion.",
  },
};

const arrowOffsets: Record<string, readonly [number, number]> = {
  ArrowUp: [-1, 0],
  ArrowDown: [1, 0],
  ArrowLeft: [0, -1],
  ArrowRight: [0, 1],
};

function blankBoard(): number[][] {
  return Array.from({ length: SIZE }, () => Array<number>(SIZE).fill(0));
}

export function App() {
  const [board, setBoard] = useState(blankBoard);
  const [result, setResult] = useState<CheckResult | null>(null);
  const [error, setError] = useState("");
  const [checking, setChecking] = useState(false);
  const [recognition, setRecognition] = useState<Recognition | null>(null);
  const [uncertain, setUncertain] = useState<Set<number>>(() => new Set());
  const [selectedCell, setSelectedCell] = useState<[number, number] | null>(
    null,
  );
  const cells = useRef<(HTMLInputElement | null)[]>([]);
  const request = useRef<AbortController | null>(null);

  const filled = board.flat().filter(Boolean).length;
  const conflictingCells = new Set(
    result?.conflicts.flatMap(({ cells }) =>
      cells.map(([row, column]) => row * SIZE + column),
    ),
  );

  function updateBoard(newBoard: number[][]) {
    request.current?.abort();
    request.current = null;
    setChecking(false);
    setError("");
    setResult(null);
    setBoard(newBoard);
  }

  function changeCell(row: number, column: number, value: string) {
    if (!/^[1-9]?$/.test(value)) return;

    const newBoard = board.map((digits) => [...digits]);
    newBoard[row][column] = Number(value);
    updateBoard(newBoard);
    confirmCell(row * SIZE + column);
  }

  function confirmCell(index: number) {
    setUncertain((current) => {
      if (!current.has(index)) return current;
      const updated = new Set(current);
      updated.delete(index);
      return updated;
    });
  }

  function clearRecognition() {
    setRecognition(null);
    setUncertain(new Set());
    setSelectedCell(null);
  }

  function applyRecognition(photo: Recognition) {
    updateBoard(photo.board);
    setRecognition(photo);
    setUncertain(
      new Set(photo.uncertain.map(([row, column]) => row * SIZE + column)),
    );
    setSelectedCell(photo.uncertain[0] ?? null);
  }

  function moveFocus(event: KeyboardEvent, row: number, column: number) {
    const offset = arrowOffsets[event.key];
    if (!offset) return;

    event.preventDefault();
    const nextRow = row + offset[0];
    const nextColumn = column + offset[1];
    if (
      nextRow >= 0 &&
      nextRow < SIZE &&
      nextColumn >= 0 &&
      nextColumn < SIZE
    ) {
      cells.current[nextRow * SIZE + nextColumn]?.focus();
    }
  }

  async function checkBoard(event: SubmitEvent<HTMLFormElement>) {
    event.preventDefault();
    request.current?.abort();
    const controller = new AbortController();
    request.current = controller;
    setChecking(true);
    setResult(null);
    setError("");

    try {
      const response = await fetch("/api/check", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ board }),
        signal: controller.signal,
      });
      if (!response.ok) throw new Error("Board check failed");
      const checkedBoard: CheckResult = await response.json();
      if (request.current === controller) setResult(checkedBoard);
    } catch {
      if (request.current === controller) {
        setError("Check that the local API is running, then try again.");
      }
    } finally {
      if (request.current === controller) {
        request.current = null;
        setChecking(false);
      }
    }
  }

  const status = result
    ? results[result.status]
    : {
        title: "Ready to check",
        description: "Results and any conflicts will appear here.",
      };

  return (
    <main className="workspace">
      <header className="page-header">
        <h1>Sudoku Checker</h1>
        <p>
          Upload a photo or enter your Sudoku by hand, then check the board.
        </p>
      </header>

      <form className="layout" onSubmit={checkBoard}>
        <section className="board-panel" aria-labelledby="board-heading">
          <div className="board-header">
            <h2 id="board-heading">Your board</h2>
            <span>{filled} of 81 filled</span>
          </div>
          <div className="board" role="group" aria-labelledby="board-heading">
            {board.flatMap((digits, row) =>
              digits.map((digit, column) => {
                const index = row * SIZE + column;
                const conflict = conflictingCells.has(index);
                const needsReview = uncertain.has(index);
                return (
                  <input
                    key={index}
                    ref={(element) => {
                      cells.current[index] = element;
                    }}
                    className={`cell${column === 2 || column === 5 ? " box-right" : ""}${row === 2 || row === 5 ? " box-bottom" : ""}`}
                    aria-label={`Row ${row + 1}, column ${column + 1}`}
                    aria-invalid={conflict || undefined}
                    aria-describedby={needsReview ? "photo-review" : undefined}
                    data-review={needsReview || undefined}
                    inputMode="numeric"
                    autoComplete="off"
                    maxLength={1}
                    value={digit || ""}
                    onChange={(event) =>
                      changeCell(row, column, event.target.value)
                    }
                    onFocus={(event) => {
                      event.target.select();
                      setSelectedCell([row, column]);
                    }}
                    onClick={(event) => {
                      event.currentTarget.select();
                      setSelectedCell([row, column]);
                    }}
                    onKeyDown={(event) => moveFocus(event, row, column)}
                  />
                );
              }),
            )}
          </div>
          {recognition && (
            <div className="review-row">
              <p id="photo-review" aria-live="polite">
                {uncertain.size
                  ? `${uncertain.size} highlighted ${uncertain.size === 1 ? "cell needs" : "cells need"} review.`
                  : "Review the recognized digits against the photo."}
              </p>
              {selectedCell &&
                uncertain.has(selectedCell[0] * SIZE + selectedCell[1]) && (
                  <button
                    type="button"
                    onClick={() => {
                      const index = selectedCell[0] * SIZE + selectedCell[1];
                      confirmCell(index);
                      cells.current[index]?.focus();
                    }}
                  >
                    Confirm cell
                  </button>
                )}
            </div>
          )}
          <div className="board-footer">
            <button
              type="button"
              onClick={() => {
                clearRecognition();
                updateBoard(EXAMPLE);
              }}
            >
              Load example
            </button>
            <button
              type="button"
              onClick={() => {
                clearRecognition();
                updateBoard(blankBoard());
              }}
              disabled={
                !filled && !result && !error && !checking && !recognition
              }
            >
              Clear board
            </button>
          </div>
        </section>

        <aside className="sidebar">
          <div
            className="result-panel"
            aria-live="polite"
            data-status={error ? "error" : result?.status}
          >
            <h2>
              {checking
                ? "Checking board…"
                : error
                  ? "Unable to check"
                  : status.title}
            </h2>
            <p>
              {checking
                ? "Checking rows, columns, boxes, and possible completions."
                : error || status.description}
            </p>
            {!!result?.conflicts.length && (
              <ul className="conflicts" aria-label="Repeated digits">
                {result.conflicts.map(({ group, index, digit }) => (
                  <li key={`${group}-${index}-${digit}`}>
                    <span>
                      {group} {index + 1}
                    </span>
                    <strong>Repeated {digit}</strong>
                  </li>
                ))}
              </ul>
            )}
          </div>
          <button className="check-button" type="submit" disabled={checking}>
            Check board
          </button>
          <PhotoPanel
            recognition={recognition}
            cell={selectedCell}
            onPick={clearRecognition}
            onResult={applyRecognition}
          />
          <p className="keyboard-help">
            Enter digits 1–9. Use the arrow keys to move and Backspace to clear
            a cell.
          </p>
        </aside>
      </form>
    </main>
  );
}
