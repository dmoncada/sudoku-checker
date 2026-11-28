# Sudoku Checker

Upload a photo of a standard 9×9 Sudoku or enter it by hand, then check the
board with a local Python API. **Load example** fills the grid with the
hand-verified transcription of `sudoku.jpg`.

## Run locally

Install [uv](https://docs.astral.sh/uv/) and Node.js 22.13+ (22.x) or 24+.
From the project root, run the API in one terminal:

```sh
uv sync
uv run fastapi dev --host 127.0.0.1 --port 8000
```

Run the frontend in a second terminal:

```sh
npm --prefix web ci
npm --prefix web run dev
```

Open [the checker](http://127.0.0.1:5173). Vite forwards API requests to
FastAPI. [Interactive API docs](http://127.0.0.1:8000/docs) are available
directly from the backend.

To use one server, run `npm --prefix web ci` and `npm --prefix web run build`
before starting FastAPI, then open [the built checker](http://127.0.0.1:8000).

## Read a board from a photo

Choose **Upload photo** and select a JPEG or PNG up to 10 MiB and 25 megapixels.
The browser shows the straightened photo and populates the editable grid.
Select a cell to see its photo crop. Correct a highlighted digit or choose
**Confirm cell** if it already matches. Review the other digits against the
photo, then choose **Check board**.

If automatic detection fails, mark the grid's top-left, top-right,
bottom-right, and bottom-left outer corners, then choose **Read grid**.
You can also mark the corners of an automatically detected grid again.

To recognize a photo from the command line and print the grid and review list:

```sh
curl -fsS http://127.0.0.1:8000/api/recognize -F 'image=@sudoku.jpg' |
  uv run python -c 'import json,sys; result=json.load(sys.stdin); print(*result["board"], sep="\n"); print("Review:", result["uncertain"])'
```

The API returns `board` with `0` for blanks, zero-based `uncertain` cell
coordinates, a straightened JPEG data URL in `image`, and `x_lines` and
`y_lines` in image pixels for locating cell crops. For manual detection,
include a `corners` multipart field containing four `[x, y]` pairs in the
order above, each normalized to the EXIF-oriented image dimensions.

Recognition runs locally with OpenCV and bundled classifier weights. The
original `sudoku.jpg` reads 78 of 81 digits correctly before edits, with all
three errors among the 32 highlighted cells. Rotated and low-contrast copies
read 78 and 77 of 81 digits correctly, with all errors highlighted in both
copies. The automated suite also checks blank cells on generated printed
boards, including a perspective tilt and lighting gradient. Review marks
are heuristic and should guide a visual check.

The weights were trained on [MNIST](https://keras.io/api/datasets/mnist/)
(Yann LeCun and Corinna Cortes, CC BY-SA 3.0) and generated printed glyphs.
To reproduce the weights with a local `mnist.npz`, run
`uv run python -m scripts.train_digits /path/to/mnist.npz`.

## Check a board through the API

Send a JSON object to `POST /api/check` with a `board` containing exactly
nine rows of nine integers. Use `0` for blank cells and `1`–`9` for digits.

```sh
uv run python -c 'import json; print(json.dumps({"board": [[0] * 9 for _ in range(9)]}))' |
  curl -fsS http://127.0.0.1:8000/api/check \
    -H 'Content-Type: application/json' --data-binary @-
```

| Status | Meaning |
| --- | --- |
| `correct` | The completed board satisfies the Sudoku rules. |
| `conflicts` | One or more digits repeat in a row, column, or box. |
| `solvable` | The partial board has at least one valid completion. |
| `unsolvable` | There are no immediate conflicts, but the partial board has no valid completion. |

Each conflict includes the repeated digit, affected group, and cell coordinates.
API indices are zero-based, with boxes listed left to right and top to bottom.
The browser displays one-based labels.

## Verify

```sh
uv run pytest
uv run ruff check
uv run ty check
npm --prefix web run lint
npm --prefix web run build
```

## Run the container locally

Start Docker, then run from the project root:

```sh
docker compose up --build --wait
curl -fsS http://127.0.0.1:8080/api/health
```

Open [the containerized checker](http://127.0.0.1:8080) and upload
`sudoku.jpg`. Compose serves the frontend and API together. Use
`SUDOKU_PORT=8081 docker compose up --build --wait` if port 8080 is in use.
Run `docker compose down` to stop it.

## Deploy to GCP

See the [deployment guide](deploy/README.md) for project creation, registry
setup, and release commands.
