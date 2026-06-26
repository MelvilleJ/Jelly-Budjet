from datetime import datetime, timedelta, timezone

import psycopg

from config import DATABASE_URL

SCHEMA = """
CREATE TABLE IF NOT EXISTS downloads (
    source       TEXT   NOT NULL,          -- 'sonarr' | 'radarr'
    file_id      BIGINT NOT NULL,          -- episodeFile.id / movieFile.id
    media_id     BIGINT,                   -- series.id / movie.id
    title        TEXT,                     -- series or movie title
    detail       TEXT,                     -- 'S18E03 - ...' / release year
    size_bytes   BIGINT,
    added_at     TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (source, file_id)
);
CREATE INDEX IF NOT EXISTS downloads_added_at_idx ON downloads (added_at);
"""


def connect():
    if not DATABASE_URL:
        raise RuntimeError("DATABASE_URL is not set - copy .env.example to .env and fill it in.")
    return psycopg.connect(DATABASE_URL)


def init_db():
    """Create the table/index if they don't already exist."""
    with connect() as conn:
        conn.execute(SCHEMA)


def record_download(conn, *, source, file_id, media_id, title, detail, size_bytes, added_at):
    """Insert (or refresh) a tracked file. Re-imports clear deleted_at."""
    conn.execute(
        """
        INSERT INTO downloads (source, file_id, media_id, title, detail, size_bytes, added_at)
        VALUES (%(source)s, %(file_id)s, %(media_id)s, %(title)s, %(detail)s, %(size_bytes)s, %(added_at)s)
        ON CONFLICT (source, file_id) DO UPDATE SET
            media_id   = COALESCE(EXCLUDED.media_id, downloads.media_id),
            title      = EXCLUDED.title,
            detail     = COALESCE(EXCLUDED.detail, downloads.detail),
            size_bytes = EXCLUDED.size_bytes,
            added_at   = EXCLUDED.added_at
        """,
        {
            "source": source,
            "file_id": file_id,
            "media_id": media_id,
            "title": title,
            "detail": detail,
            "size_bytes": size_bytes,
            "added_at": added_at,
        },
    )


def get_deletable(conn, days, source=None):
    """Rows still on disk whose file was added at least `days` days ago."""
    cutoff = datetime.now(timezone.utc) - timedelta(days=days)
    params = [cutoff]
    sql = """
        SELECT source, file_id, media_id, title, detail, size_bytes, added_at
        FROM downloads
        WHERE added_at < %s
    """
    if source:
        sql += " AND source = %s"
        params.append(source)
    sql += " ORDER BY source, added_at"
    return conn.execute(sql, params).fetchall()


def remove_download(conn, source, file_id):
    """Drop the row once its file has been deleted from disk."""
    conn.execute(
        "DELETE FROM downloads WHERE source = %s AND file_id = %s",
        (source, file_id),
    )
