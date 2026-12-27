import subprocess

from fastapi.testclient import TestClient
from sqlalchemy import text

from services.api import main


def test_library(tmp_path, monkeypatch):
    monkeypatch.setattr(main, "media", tmp_path)
    client = TestClient(main.app)
    other = TestClient(main.app)
    base = "/api/v1/matches"
    assert client.get(base).json() == []
    clip = subprocess.check_output([
        "ffmpeg", "-v", "error", "-f", "lavfi", "-i", "color=blue:s=320x180:d=1",
        "-c:v", "libx264", "-movflags", "frag_keyframe+empty_moov", "-f", "mp4", "-"
    ])

    def send(content, permission=True):
        return client.post(base, params=dict(name="Test", permission=permission),
                           headers={"x-volley": "upload"}, content=content)

    assert send(clip, False).status_code == 403
    assert send(b"invalid").status_code == 422
    monkeypatch.setattr(main, "limit", len(clip))
    assert send(clip + b"x").status_code == 413
    assert not list(tmp_path.iterdir())
    created = send(clip)
    assert created.status_code == 201, created.text
    key = created.json()["id"]
    try:
        endpoint = f"{base}/{key}"
        event = dict(id="10000000-0000-4000-a000-000000000001", revision=0,
                     ms=300, kind="Serve", team="Home", state="Pending")
        assert other.get(endpoint+"/history").status_code == 404
        assert other.post(endpoint+"/events", json=event).status_code == 404
        def save(**updates):
            return client.post(endpoint+"/events", json={**event, **updates})
        assert save(ms=999999).status_code == 422
        assert save(kind="Rally", team="Both", end=100).status_code == 422
        assert save().json()["revision"] == 1
        assert save().status_code == 409
        assert save(revision=1, state="Confirmed").json()["revision"] == 2
        assert len(client.get(endpoint+"/history").json()) == 2
        url = f"{base}/{key}/video"
        assert client.get(base).json()[0]["id"] == key
        assert other.get(base).json() == []
        assert other.get(url).status_code == 404
        part = client.get(url, headers={"Range": "bytes=10-59"})
        assert part.status_code == 206 and part.content == clip[10:60]
    finally:
        with main.db.begin() as conn:
            conn.execute(text("DELETE FROM matches WHERE id=:i"), {"i": key})


def test_motion_windows():
    from services.worker.motion import intervals
    assert not list(intervals([0, 0, 40, 0], 1000))
    scores = [3]*6 + [0]*4 + [3]*3 + [0] + [3]*3
    assert list(intervals(scores, 4200)) == [(0, 1750), (2250, 4200)]
