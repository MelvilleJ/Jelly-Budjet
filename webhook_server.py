from contextlib import asynccontextmanager
from datetime import datetime, timezone

from fastapi import FastAPI, Header, HTTPException, Request

import db
from config import WEBHOOK_TOKEN
from sources import SOURCES
from util import parse_dt


@asynccontextmanager
async def lifespan(app: FastAPI):
    db.init_db()          # ensure the table exists on startup
    yield


app = FastAPI(title="Media cleanup tracker", lifespan=lifespan)


def _sonarr_record(payload):
    episode_file = payload.get("episodeFile") or {}
    file_id = episode_file.get("id")
    if not file_id:
        return None
    series = payload.get("series") or {}
    episode = (payload.get("episodes") or [{}])[0]
    season, number = episode.get("seasonNumber"), episode.get("episodeNumber")
    if season is not None and number is not None:
        detail = f"S{season:02d}E{number:02d}"
        if episode.get("title"):
            detail += f" - {episode['title']}"
    else:
        detail = episode.get("title")
    return dict(
        file_id=file_id, media_id=series.get("id"), title=series.get("title"),
        detail=detail, size_bytes=episode_file.get("size"),
        added_at=parse_dt(episode_file.get("dateAdded")),
    )


def _radarr_record(payload):
    movie_file = payload.get("movieFile") or {}
    file_id = movie_file.get("id")
    if not file_id:
        return None
    movie = payload.get("movie") or {}
    year = movie.get("year")
    return dict(
        file_id=file_id, media_id=movie.get("id"), title=movie.get("title"),
        detail=str(year) if year else None, size_bytes=movie_file.get("size"),
        added_at=parse_dt(movie_file.get("dateAdded")),
    )


_PARSERS = {"sonarr": _sonarr_record, "radarr": _radarr_record}


@app.get("/health")
def health():
    return {"status": "ok", "sources": sorted(SOURCES)}


@app.post("/{source}/webhook")
async def webhook(source: str, request: Request,
                  x_webhook_token: str | None = Header(default=None)):
    if source not in _PARSERS:
        raise HTTPException(status_code=404, detail=f"unknown source: {source}")
    if WEBHOOK_TOKEN and x_webhook_token != WEBHOOK_TOKEN:
        raise HTTPException(status_code=401, detail="invalid webhook token")

    payload = await request.json()
    event = payload.get("eventType")

    if event == "Test":
        return {"ok": True, "test": True}
    if event != "Download":          # both apps use "Download" for the import event
        return {"ok": True, "ignored": event}

    record = _PARSERS[source](payload)
    if not record:
        return {"ok": True, "no_file": True}

    record["added_at"] = record["added_at"] or datetime.now(timezone.utc)
    with db.connect() as conn:
        db.record_download(conn, source=source, **record)

    return {"ok": True, "source": source, "recorded": record["file_id"]}
