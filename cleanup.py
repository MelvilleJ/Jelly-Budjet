"""DB-driven cleanup: unmonitor + delete the specific files that have aged out.

Dry-run by default - pass --apply to actually act via the Sonarr/Radarr API.

To make a deletion stick we first UNMONITOR the item; otherwise Sonarr/Radarr
will re-download it on the next RSS sync or scheduled search.
"""
import argparse

import requests

import db
from config import DELETION_DAYS
from sources import SOURCES
from util import human_size

# Lazily-built per-series map {episodeFileId: episodeId} so we only fetch a
# given Sonarr series' episode list once per run.
_sonarr_ep_cache = {}


def _sonarr_episode_id(src, series_id, file_id):
    if series_id not in _sonarr_ep_cache:
        eps = requests.get(f"{src.api}/episode", headers=src.headers,
                           params={"seriesId": series_id}, timeout=30).json()
        _sonarr_ep_cache[series_id] = {
            e["episodeFileId"]: e["id"] for e in eps if e.get("episodeFileId")
        }
    return _sonarr_ep_cache[series_id].get(file_id)


def unmonitor(source, media_id, file_id):
    """Unmonitor the movie (Radarr) or episode (Sonarr). Returns True on success."""
    src = SOURCES[source]
    if media_id is None:
        return False

    if source == "radarr":
        r = requests.put(f"{src.api}/movie/editor", headers=src.headers,
                         json={"movieIds": [media_id], "monitored": False}, timeout=15)
        r.raise_for_status()
        return True

    if source == "sonarr":
        episode_id = _sonarr_episode_id(src, media_id, file_id)
        if episode_id is None:
            return False
        r = requests.put(f"{src.api}/episode/monitor", headers=src.headers,
                         json={"episodeIds": [episode_id], "monitored": False}, timeout=15)
        r.raise_for_status()
        return True

    return False


def delete_file(source, file_id):
    """Delete the file. Returns True if deleted (or already gone)."""
    src = SOURCES[source]
    r = requests.delete(f"{src.api}/{src.file_endpoint}/{file_id}",
                        headers=src.headers, timeout=15)
    if r.status_code == 404:
        return True
    r.raise_for_status()
    return True


def main():
    parser = argparse.ArgumentParser(description="Unmonitor + delete aged-out media files tracked in Postgres.")
    parser.add_argument("--apply", action="store_true",
                        help="actually unmonitor + delete (default: dry run)")
    parser.add_argument("--days", type=int, default=DELETION_DAYS,
                        help=f"age threshold in days (default {DELETION_DAYS})")
    parser.add_argument("--source", choices=("sonarr", "radarr"),
                        help="limit to a single source")
    parser.add_argument("--no-unmonitor", action="store_true",
                        help="delete files without unmonitoring (NOT recommended - they may re-download)")
    args = parser.parse_args()

    mode = "DELETE" if args.apply else "DRY  "
    if not args.apply:
        print(f"DRY RUN - nothing will change. Threshold: added >= {args.days} days ago.\n")

    count = 0
    freed = 0
    with db.connect() as conn:
        rows = db.get_deletable(conn, args.days, source=args.source)
        if not rows:
            print("Nothing to delete.")
            return

        for source, file_id, media_id, title, detail, size, added in rows:
            if args.apply and source not in SOURCES:
                print(f"[SKIP ] {source} not configured - cannot delete file {file_id}")
                continue
            label = f"{title} {detail}".strip() if detail else (title or "?")
            note = ""
            if args.apply:
                if not args.no_unmonitor:
                    try:
                        if unmonitor(source, media_id, file_id):
                            note = " (unmonitored)"
                        else:
                            note = " (WARN: could not unmonitor - may re-download)"
                    except requests.HTTPError as e:
                        note = f" (WARN: unmonitor failed: {e.response.status_code})"
                try:
                    delete_file(source, file_id)
                    db.remove_download(conn, source, file_id)
                except requests.HTTPError as e:
                    note += f" (ERROR: delete failed: {e.response.status_code} - row kept)"
                    print(f"[ERROR] {source:6} {label} - file {file_id}{note}")
                    continue
            print(f"[{mode}] {source:6} {label} - added {added:%Y-%m-%d} - "
                  f"{human_size(size)} (file {file_id}){note}")
            count += 1
            freed += size or 0

    verb = "Deleted" if args.apply else "Would delete"
    print(f"\n{verb} {count} file(s), freeing {human_size(freed)}.")


if __name__ == "__main__":
    main()
