import os

from dotenv import load_dotenv

load_dotenv()

# ---------- Sonarr (TV) ----------
SONARR_URL     = os.environ.get("SONARR_URL", "").rstrip("/")
SONARR_API_KEY = os.environ.get("SONARR_API_KEY", "")

# ---------- Radarr (movies) ----------
RADARR_URL     = os.environ.get("RADARR_URL", "").rstrip("/")
RADARR_API_KEY = os.environ.get("RADARR_API_KEY", "")

# ---------- Retention ----------
DELETION_DAYS = int(os.environ.get("DELETION_DAYS", "60"))

# ---------- Postgres ----------
# e.g. postgresql://user:password@192.168.100.219:5432/media_cleanup
DATABASE_URL = os.environ.get("DATABASE_URL", "")

# ---------- Webhook auth (optional shared secret) ----------
# If set, Sonarr/Radarr must send this value in the `X-Webhook-Token` header.
WEBHOOK_TOKEN = os.environ.get("WEBHOOK_TOKEN") or None
