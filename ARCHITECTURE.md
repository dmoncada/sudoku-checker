# Sudoku Checker architecture

Sudoku Checker packages a React and TypeScript frontend and a Python FastAPI
backend in one container. Docker Compose runs the app locally, and Google
Cloud Run serves the same container in production.

```mermaid
flowchart LR
    Browser["Browser"] -->|"HTTPS · sudoku.dmoncada.net"| Run["Google Cloud Run"]
    DNS["Cloudflare DNS"] -.->|"CNAME to Google"| Run
    Run --> UI["React frontend"]
    Run --> API["FastAPI"]
    API --> Recognition["OpenCV and bundled digit classifier"]
    API --> Solver["Sudoku validator and solver"]
```

## Request flow

- `POST /api/recognize` accepts a JPEG or PNG, straightens the board with
  OpenCV, and reads the 81 cell crops with a bundled digit classifier. It
  returns the editable grid, straightened preview, and cells flagged for
  review. In the browser, users can correct or confirm digits and mark the
  grid corners manually if automatic detection fails.
- `POST /api/check` validates the reviewed or manually entered board. It
  reports duplicate cells and checks whether a partial board has a valid
  completion.
- `GET /api/health` serves the health check used by Compose and Cloud Run.

The app processes photos per request and uses no database or persistent photo
storage.

## Local development

`docker compose up --build --wait` starts the frontend and API at
`http://127.0.0.1:8080`. For live editing, Vite and FastAPI can run in separate
processes, with Vite forwarding `/api` to the backend. [Local setup](README.md#run-locally)

## Deployment

`deploy/release.sh` builds a `linux/amd64` image and pushes it to Artifact
Registry. OpenTofu deploys that image to Cloud Run by digest. It also manages
the Cloud Run custom domain mapping and the Cloudflare DNS-only record for
`sudoku.dmoncada.net`. Google manages the HTTPS certificate. A versioned Cloud
Storage bucket holds OpenTofu state. [Deployment guide](deploy/README.md)
