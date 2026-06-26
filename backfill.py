"""One-off (idempotent) import of files that already exist in Sonarr/Radarr.

Webhooks only log files imported after the service goes live, so run this once
on first deploy to seed the table with everything already on disk. Runs for
every configured source.
"""
import requests

import db
from sources import SOURCES
from util import parse_dt


def backfill_sonarr(conn, src):
    series_list = requests.get(f"{src.api}/series", headers=src.headers, timeout=60).json()
    count = 0
    for series in series_list:
        files = requests.get(
            f"{src.api}/episodefile", headers=src.headers,
            params={"seriesId": series["id"]}, timeout=30,
        ).json()
        for f in files:
            db.record_download(
                conn, source="sonarr", file_id=f["id"], media_id=series["id"],
                title=series.get("title"),
                detail=(f"S{f['seasonNumber']:02d}" if f.get("seasonNumber") is not None else None),
                size_bytes=f.get("size"), added_at=parse_dt(f.get("dateAdded")),
            )
            count += 1
    return count


def backfill_radarr(conn, src):
    movies = requests.get(f"{src.api}/movie", headers=src.headers, timeout=60).json()
    count = 0
    for movie in movies:
        if not movie.get("hasFile"):
            continue
        mf = movie.get("movieFile")
        if not mf:                       # older Radarr doesn't embed the file
            files = requests.get(
                f"{src.api}/moviefile", headers=src.headers,
                params={"movieId": movie["id"]}, timeout=30,
            ).json()
            mf = files[0] if files else None
        if not mf:
            continue
        db.record_download(
            conn, source="radarr", file_id=mf["id"], media_id=movie["id"],
            title=movie.get("title"),
            detail=str(movie["year"]) if movie.get("year") else None,
            size_bytes=mf.get("size"), added_at=parse_dt(mf.get("dateAdded")),
        )
        count += 1
    return count


_BACKFILLERS = {"sonarr": backfill_sonarr, "radarr": backfill_radarr}


def backfill():
    db.init_db()
    with db.connect() as conn:
        for name, src in SOURCES.items():
            count = _BACKFILLERS[name](conn, src)
            print(f"  {name}: {count} file(s)")
    print("\nBackfill complete.")


if __name__ == "__main__":
    if not SOURCES:
        raise SystemExit("No sources configured - set SONARR_API_KEY / RADARR_* in .env")
    backfill()
