import type { KeyboardEvent, MouseEvent } from "react";
import { useEffect, useRef, useState } from "react";

type Point = [number, number];

export type Recognition = {
  board: number[][];
  uncertain: Point[];
  image: string;
  x_lines: number[];
  y_lines: number[];
  image_size: number;
};

const cornerNames = ["top left", "top right", "bottom right", "bottom left"];
const defaultCursor: Point = [0.5, 0.5];

type Props = {
  recognition: Recognition | null;
  cell: Point | null;
  onPick: () => void;
  onResult: (result: Recognition) => void;
};

export function PhotoPanel({ recognition, cell, onPick, onResult }: Props) {
  const [source, setSource] = useState<{ file: File; url: string } | null>(
    null,
  );
  const [loading, setLoading] = useState(false);
  const [message, setMessage] = useState("");
  const [marking, setMarking] = useState(false);
  const [corners, setCorners] = useState<Point[]>([]);
  const [cursor, setCursor] = useState<Point>(defaultCursor);
  const request = useRef<AbortController | null>(null);

  useEffect(
    () => () => {
      if (source) URL.revokeObjectURL(source.url);
    },
    [source],
  );

  async function readPhoto(file: File, points?: Point[]) {
    request.current?.abort();
    const controller = new AbortController();
    request.current = controller;
    setLoading(true);
    setMessage("");
    const data = new FormData();
    data.append("image", file);
    if (points) data.append("corners", JSON.stringify(points));

    try {
      const response = await fetch("/api/recognize", {
        method: "POST",
        body: data,
        signal: controller.signal,
      });
      const payload = await response.json();
      if (request.current !== controller) return;
      if (!response.ok) {
        if (payload.detail?.code === "grid_not_found") {
          setMarking(true);
          setMessage(payload.detail.message);
        } else {
          setMessage(
            typeof payload.detail === "string"
              ? payload.detail
              : "The photo could not be read.",
          );
        }
        return;
      }
      onResult(payload as Recognition);
      setMarking(false);
      setCorners([]);
    } catch {
      if (request.current === controller) {
        setMessage(
          "The photo could not be read. Check that the API is running and try again.",
        );
      }
    } finally {
      if (request.current === controller) {
        request.current = null;
        setLoading(false);
      }
    }
  }

  function pickPhoto(file: File) {
    request.current?.abort();
    request.current = null;
    setMarking(false);
    setCorners([]);
    setCursor(defaultCursor);
    if (file.size > 10 * 1024 * 1024) {
      setLoading(false);
      setMessage("Choose an image up to 10 MiB.");
      return;
    }
    onPick();
    setSource({ file, url: URL.createObjectURL(file) });
    void readPhoto(file);
  }

  function mark(point: Point) {
    setCorners((current) =>
      current.length < 4 ? [...current, point] : current,
    );
  }

  function markWithPointer(event: MouseEvent<HTMLDivElement>) {
    if (!marking || loading) return;
    const rect = event.currentTarget.getBoundingClientRect();
    mark([
      Math.min(1, Math.max(0, (event.clientX - rect.left) / rect.width)),
      Math.min(1, Math.max(0, (event.clientY - rect.top) / rect.height)),
    ]);
  }

  function markWithKeyboard(event: KeyboardEvent<HTMLDivElement>) {
    if (loading) return;
    if (event.key === "Enter" || event.key === " ") {
      event.preventDefault();
      mark(cursor);
      return;
    }
    const step = event.shiftKey ? 0.05 : 0.01;
    const x =
      event.key === "ArrowLeft" ? -step : event.key === "ArrowRight" ? step : 0;
    const y =
      event.key === "ArrowUp" ? -step : event.key === "ArrowDown" ? step : 0;
    if (!x && !y) return;
    event.preventDefault();
    setCursor(([left, top]) => [
      Math.min(1, Math.max(0, left + x)),
      Math.min(1, Math.max(0, top + y)),
    ]);
  }

  const preview = marking ? source?.url : (recognition?.image ?? source?.url);
  const photoCell =
    recognition && cell
      ? {
          x: recognition.x_lines[cell[1]],
          y: recognition.y_lines[cell[0]],
          w: recognition.x_lines[cell[1] + 1] - recognition.x_lines[cell[1]],
          h: recognition.y_lines[cell[0] + 1] - recognition.y_lines[cell[0]],
        }
      : null;

  return (
    <section className="photo-panel" aria-labelledby="photo-heading">
      <div className="photo-header">
        <h2 id="photo-heading">Board photo</h2>
        <label className="photo-picker">
          {source ? "Choose another photo" : "Upload photo"}
          <input
            type="file"
            accept="image/jpeg,image/png,.jpg,.jpeg,.png"
            onChange={(event) => {
              const file = event.currentTarget.files?.[0];
              if (file) pickPhoto(file);
              event.currentTarget.value = "";
            }}
          />
        </label>
      </div>
      {loading && <p role="status">Reading photo…</p>}
      {message && (
        <p role="status" className="photo-message">
          {message}
        </p>
      )}
      {preview && (
        <div
          className={marking ? "photo-preview marking" : "photo-preview"}
          role={marking ? "group" : undefined}
          aria-label={marking ? "Mark grid corners" : undefined}
          aria-describedby={marking ? "corner-help" : undefined}
          tabIndex={marking ? 0 : undefined}
          onClick={marking ? markWithPointer : undefined}
          onKeyDown={marking ? markWithKeyboard : undefined}
        >
          <img
            src={preview}
            alt={
              marking || !recognition
                ? "Uploaded Sudoku photo"
                : "Straightened Sudoku photo"
            }
          />
          {marking &&
            corners.map(([x, y], index) => (
              <span
                className="corner-marker"
                key={index}
                style={{ left: `${x * 100}%`, top: `${y * 100}%` }}
              >
                {index + 1}
              </span>
            ))}
          {marking && (
            <span
              aria-hidden="true"
              className="corner-cursor"
              style={{
                left: `${cursor[0] * 100}%`,
                top: `${cursor[1] * 100}%`,
              }}
            >
              +
            </span>
          )}
        </div>
      )}
      {source && marking && (
        <>
          <p id="corner-help" aria-live="polite">
            {corners.length < 4
              ? `Mark the ${cornerNames[corners.length]} corner. Use a pointer or arrow keys and Enter.`
              : "Four corners marked. Read the selected grid or undo the last point."}
          </p>
          <div className="photo-actions">
            <button
              type="button"
              disabled={!corners.length || loading}
              onClick={() => setCorners(corners.slice(0, -1))}
            >
              Undo point
            </button>
            <button
              type="button"
              disabled={corners.length !== 4 || loading}
              onClick={() => void readPhoto(source.file, corners)}
            >
              Read grid
            </button>
            <button
              type="button"
              disabled={loading}
              onClick={() => {
                setCorners([]);
                setMarking(false);
                setMessage("");
              }}
            >
              Cancel
            </button>
          </div>
        </>
      )}
      {source && !marking && !loading && (
        <div className="photo-actions">
          <button
            type="button"
            onClick={() => {
              setMarking(true);
              setMessage("");
            }}
          >
            Mark corners
          </button>
        </div>
      )}
      {recognition && photoCell && cell && !marking && (
        <div className="cell-preview">
          <div
            className="crop"
            style={{ aspectRatio: photoCell.w / photoCell.h }}
          >
            <img
              src={recognition.image}
              alt={`Photo crop of row ${cell[0] + 1}, column ${cell[1] + 1}`}
              style={{
                width: `${(100 * recognition.image_size) / photoCell.w}%`,
                left: `${(-100 * photoCell.x) / photoCell.w}%`,
                top: `${(-100 * photoCell.y) / photoCell.h}%`,
              }}
            />
          </div>
          <p>
            Row {cell[0] + 1}, column {cell[1] + 1}
          </p>
        </div>
      )}
    </section>
  );
}
