from typing import Literal
from uuid import UUID, uuid5
from services.worker.motion import scan

from pydantic import BaseModel, Field


import json
import os
import secrets
import subprocess
from pathlib import Path
from uuid import uuid4

from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from sqlalchemy import create_engine, text

app = FastAPI()
app.add_middleware(CORSMiddleware, allow_origins=["http://127.0.0.1:3000"],
                   allow_credentials=True, allow_methods=["GET", "POST"], allow_headers=["*"])
db = create_engine("postgresql+psycopg://volley:" + os.environ["POSTGRES_PASSWORD"]
                   + "@127.0.0.1:55439/volley")
media = Path("artifacts/videos")
media.mkdir(parents=True, exist_ok=True, mode=0o700)
limit = int(os.getenv("VIDEO_BYTES", 32 * 1024**2))

with db.begin() as conn:
    conn.execute(text("""CREATE TABLE IF NOT EXISTS matches (
        id varchar(32) PRIMARY KEY, workspace text NOT NULL, name text NOT NULL,
        duration float NOT NULL, created timestamptz DEFAULT now())"""))


@app.get("/api/v1/matches")
def matches(request: Request, response: Response):
    response.headers["Cache-Control"] = "no-store"
    workspace = request.cookies.get("volley")
    if not workspace:
        response.set_cookie("volley", secrets.token_urlsafe(), httponly=True,
                            samesite="strict", max_age=604800)
        return []
    with db.connect() as conn:
        return [dict(row) for row in conn.execute(text(
            "SELECT id,name,duration FROM matches WHERE workspace=:w ORDER BY created DESC"
        ), {"w": workspace}).mappings()]


def probe(path):
    try:
        result = subprocess.run([
            "ffprobe", "-v", "error", "-protocol_whitelist", "file", "-f", "mov",
            "-select_streams", "v:0", "-show_entries",
            "stream=codec_name,duration:format_tags=major_brand", "-of", "json", str(path)
        ], capture_output=True, timeout=10, check=True)
        info = json.loads(result.stdout)
        video = info["streams"][0]
        brand = info["format"]["tags"]["major_brand"]
        seconds = float(video["duration"])
        if (brand in ("isom", "mp41", "mp42", "iso2", "avc1", "iso5", "iso6")
                and video["codec_name"] == "h264" and 0 < seconds < 86400):
            return seconds
    except (subprocess.SubprocessError, ValueError, KeyError, IndexError):
        pass
    raise HTTPException(422, "Choose a supported H.264 MP4 with a valid duration.")


@app.post("/api/v1/matches", status_code=201)
async def upload(request: Request, name: str, permission: bool):
    workspace = request.cookies.get("volley")
    if not permission or not workspace or request.headers.get("x-volley") != "upload":
        raise HTTPException(403, "Open the library and confirm footage permission.")
    if not 1 <= len(name.strip()) <= 120:
        raise HTTPException(422, "Enter a match name.")
    key = uuid4().hex
    path = media / (key + ".mp4")
    try:
        with path.open("xb") as file:
            async for chunk in request.stream():
                if file.tell() + len(chunk) > limit:
                    raise HTTPException(413, f"File exceeds {limit} bytes.")
                file.write(chunk)
        duration = probe(path)
        with db.begin() as conn:
            conn.execute(text("INSERT INTO matches(id,workspace,name,duration) VALUES (:i,:w,:n,:d)"),
                         dict(i=key, w=workspace, n=name.strip(), d=duration))
    except BaseException:
        path.unlink(missing_ok=True)
        raise
    return {"id": key}


@app.get("/api/v1/matches/{key}/video")
def playback(key: str, request: Request):
    with db.connect() as conn:
        found = conn.scalar(text("SELECT id FROM matches WHERE id=:i AND workspace=:w"),
                            dict(i=key, w=request.cookies.get("volley")))
    if not found or not (media / (found + ".mp4")).exists():
        raise HTTPException(404)
    return FileResponse(media / (found + ".mp4"), media_type="video/mp4",
                        headers={"Cache-Control": "private, no-store"})


class Action(BaseModel):
    id: UUID
    revision: int = Field(ge=0)
    kind: Literal["Serve", "Attack", "Rally", "Unknown"]
    team: Literal["Home", "Away", "Both"]
    ms: int = Field(ge=0)
    end: int | None = None
    player: str = Field(default="", max_length=32)
    note: str = Field(default="", max_length=500)
    state: Literal["Pending", "Confirmed", "Rejected", "Deleted"]


with db.begin() as conn:
    conn.execute(text("""CREATE TABLE IF NOT EXISTS revisions (
        match_id varchar(32) REFERENCES matches(id) ON DELETE CASCADE,
        event_id uuid, revision integer, payload jsonb NOT NULL,
        recorded timestamptz DEFAULT now(), PRIMARY KEY(match_id,event_id,revision))"""))


def owned(conn, key, request):
    duration = conn.scalar(text(
        "SELECT duration FROM matches WHERE id=:i AND workspace=:w"
    ), dict(i=key, w=request.cookies.get("volley")))
    if duration is None:
        raise HTTPException(404)
    return round(duration * 1000)


@app.get("/api/v1/matches/{key}/history")
def history(key: str, request: Request):
    with db.connect() as conn:
        owned(conn, key, request)
        return list(conn.scalars(text(
            "SELECT payload FROM revisions WHERE match_id=:i ORDER BY recorded, revision"
        ), dict(i=key)))


@app.post("/api/v1/matches/{key}/events")
def revise(key: str, action: Action, request: Request):
    with db.begin() as conn:
        duration = owned(conn, key, request)
        if action.ms > duration:
            raise HTTPException(422, "Event outside recording.")
        if action.kind == "Rally":
            if action.team != "Both" or action.end is None or not action.ms < action.end <= duration:
                raise HTTPException(422, "Set a rally end after the start within this recording.")
        elif action.end is not None or action.team == "Both":
            raise HTTPException(422, "Select a team for this action.")
        args = dict(i=key, e=action.id)
        current = conn.scalar(text(
            "SELECT max(revision) FROM revisions WHERE match_id=:i AND event_id=:e"
        ), args) or 0
        if action.revision != current:
            raise HTTPException(409, "Event changed. Reload to see the latest revision.")
        action.revision += 1
        saved = conn.scalar(text("""
            INSERT INTO revisions(match_id,event_id,revision,payload)
            VALUES (:i,:e,:r,CAST(:p AS jsonb))
            ON CONFLICT DO NOTHING RETURNING revision
        """), dict(**args, r=action.revision, p=action.model_dump_json()))
        if not saved:
            raise HTTPException(409, "Concurrent edit. Reload and try again.")
        return action


@app.post("/api/v1/matches/{key}/scan")
def motion(key: str, request: Request):
    if request.headers.get("x-volley") != "scan":
        raise HTTPException(403)
    with db.connect() as conn:
        duration = owned(conn, key, request)
    try:
        windows = scan(media / (key + ".mp4"), duration)
    except subprocess.SubprocessError:
        raise HTTPException(422, "Motion scan failed. Try a shorter clip.")
    with db.begin() as conn:
        for start, end in windows:
            tag = Action(id=uuid5(UUID(key), f"motion-v1/{start}/{end}"), revision=1,
                         ms=start, end=end, team="Both", kind="Rally", state="Pending",
                         note="Motion v1 · Check both boundaries")
            conn.execute(text("""
                INSERT INTO revisions(match_id,event_id,revision,payload)
                VALUES (:i,:e,1,CAST(:p AS jsonb)) ON CONFLICT DO NOTHING
            """), dict(i=key, e=tag.id, p=tag.model_dump_json()))
    return history(key, request)
