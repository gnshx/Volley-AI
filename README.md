# VolleyAI

VolleyAI aims to help volleyball coaches find rallies, verify serves and attacks, and share match reports backed by video.

**Stage** — Local upload and playback prototype. The first release targets university teams, academies and competitive clubs in India.

## First pilot

A coach independently uploads one authorized fixed-camera match, corrects suggested events, checks the clips behind the totals and exports a PDF. Measure review time against the coach's current process and ask whether they would use it for another match.

## Build order

| Milestone | Acceptance check |
|---|---|
| Discovery and rights | Document the manual workflow and secure permission for a sample match |
| Private match library | A team can upload, reopen and seek a recording. Another team cannot access it |
| Review editor | Save, edit, filter and undo timestamped actions across reloads |
| Processing | A separate worker proposes editable rally boundaries and actions with model provenance |
| Report | Confirmed counts reconcile with linked clips and PDF totals |
| Pilot | Observe independent use and record corrections, elapsed time and repeat interest |

The proposed local stack uses Next.js and TypeScript, FastAPI, PostgreSQL, Redis and an FFmpeg/PyTorch worker. Start with synthetic fixtures. Keep recordings, credentials, trained weights, private notes and raw outputs out of this public repository.

## Run the local prototype

Use synthetic clips only. The library is scoped to a seven-day browser cookie. Clearing the cookie loses access and does not delete files. Accounts, retention controls, asynchronous processing, annotations and model predictions are pending. Keep both servers on loopback. Match names may appear in local request logs.

Install Docker Compose, Python 3.13 with uv, FFmpeg with libx264 and ffprobe, and Node with npm. From the repository root run

    test -f .env || (umask 077; echo POSTGRES_PASSWORD=$(openssl rand -hex 20) > .env)
    export $(cat .env)
    docker compose up -d --wait
    uv venv
    uv pip install -r services/api/requirements.txt
    .venv/bin/python -m pytest -q
    .venv/bin/uvicorn services.api.main:app

In another terminal run

    cd apps/web
    npm ci
    npm run build
    npm start

Open http://127.0.0.1:3000 using this exact host. In apps/web run `node check.mjs` with Chrome installed to upload a generated three-second clip, reload and seek. The check leaves a synthetic recording in its isolated session.

The API streams uploads into artifacts/videos and probes H.264 metadata before recording a match in PostgreSQL. This check does not decode the entire file. VIDEO_BYTES defaults to 33554432 per upload. Check free space first. The database uses a Docker volume and initializes the prototype table on startup.

See [pilot protocol](docs/PILOT.md), [product requirements](docs/PRD.md) and [TPU experiment](research/README.md).
