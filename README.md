# Jelly Budget

Automated retention management for Sonarr and Radarr. Tracks every downloaded file in a Postgres database and deletes it after a configurable number of days, unmonitoring the item first so the *arr apps don't re-download it.

## How it works

```
Jellyseerr --> Sonarr / Radarr --> downloads file to disk
                     |
                     |  "On Import" webhook
                     v
              webhook_server (FastAPI)
                     |
                     |  INSERT (source, file_id, added_at, ...)
                     v
                  Postgres
                     |
                     |  daily cron
                     v
               cleanup.py --apply
                     |
                     |-- unmonitor episode/movie
                     |-- DELETE /api/v3/episodefile|moviefile/{id}
                     '-- DELETE row from database
```

Files older than the retention threshold (default 60 days) are unmonitored and deleted. Users can re-request a title in Jellyseerr at any time and it gets re-downloaded with a fresh retention clock.

## Project structure

```
├── webhook_server.py    # FastAPI service, receives Sonarr/Radarr webhooks
├── cleanup.py           # Unmonitor + delete aged-out files (dry-run by default)
├── backfill.py          # One-off: seed DB with files already on disk
├── db.py                # Postgres schema + queries
├── sources.py           # Source registry (Sonarr / Radarr)
├── config.py            # Reads all config from environment / .env
├── util.py              # Shared helpers
├── requirements.txt
├── .env.example
└── deploy/
    ├── setup.sh                 # Automated Linux setup script
    └── media-cleanup.service    # systemd unit file
```

## Prerequisites

- Python 3.11+
- PostgreSQL (an existing instance on your network)
- Sonarr v4+ and/or Radarr v4+ (both use the `/api/v3` endpoint)

## Quick start

```bash
git clone <repo-url> && cd jelly-budget

python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

cp .env.example .env
# edit .env with your API keys, DATABASE_URL, etc.

# seed existing files into the database
python backfill.py

# preview what would be deleted (dry run)
python cleanup.py

# start the webhook server
uvicorn webhook_server:app --host 0.0.0.0 --port 8000
```

## Production deployment

Copy the repo to your server and run the setup script:

```bash
cd /path/to/jelly-budget
sudo bash deploy/setup.sh
```

This will:

1. Create a `media-cleanup` system user
2. Install the app to `/opt/media-cleanup` with a virtualenv
3. Copy `.env.example` to `.env` (edit it with your real values)
4. Install a **systemd service** for the webhook server
5. Install a **cron job** running `cleanup.py --apply` daily at 3 AM

After setup:

```bash
sudo vim /opt/media-cleanup/.env
sudo -u media-cleanup /opt/media-cleanup/.venv/bin/python /opt/media-cleanup/backfill.py
sudo systemctl start media-cleanup
curl http://localhost:8000/health
```

### Wiring up Sonarr & Radarr

In each app, go to **Settings > Connect > add Webhook**:

| Field | Value |
|---|---|
| URL (Sonarr) | `http://<server-ip>:8000/sonarr/webhook` |
| URL (Radarr) | `http://<server-ip>:8000/radarr/webhook` |
| Triggers | On Import, On Upgrade |
| Headers | `X-Webhook-Token: <your token>` (if `WEBHOOK_TOKEN` is set in `.env`) |

Hit **Test** and you should see `{"ok": true, "test": true}`.

## Configuration

All configuration is via environment variables (or `.env` file):

| Variable | Required | Description |
|---|---|---|
| `SONARR_URL` | Yes* | Sonarr base URL (e.g. `http://192.168.1.10:8989`) |
| `SONARR_API_KEY` | Yes* | Sonarr API key (Settings > General) |
| `RADARR_URL` | Yes* | Radarr base URL (e.g. `http://192.168.1.10:7878`) |
| `RADARR_API_KEY` | Yes* | Radarr API key (Settings > General) |
| `DATABASE_URL` | Yes | Postgres connection string |
| `DELETION_DAYS` | No | Retention threshold in days (default: `60`) |
| `WEBHOOK_TOKEN` | No | Shared secret for webhook auth |

*At least one of Sonarr or Radarr must be configured.

## Usage

### Preview what would be deleted

```bash
python cleanup.py                    # all sources
python cleanup.py --source radarr    # radarr only
python cleanup.py --days 30          # custom threshold
```

### Actually delete

```bash
python cleanup.py --apply
python cleanup.py --apply --source sonarr
```

### Re-seed the database

Safe to re-run since it uses upsert and won't create duplicate rows:

```bash
python backfill.py
```

### Health check

```
GET /health
{"status": "ok", "sources": ["radarr", "sonarr"]}
```

## How unmonitoring works

When a file is deleted, the app first **unmonitors** the item in the *arr app so it won't be automatically re-downloaded:

- **Sonarr**: unmonitors the specific *episode* (the series and other episodes stay monitored)
- **Radarr**: unmonitors the *movie*

If a user wants the content again, they re-request it through Jellyseerr, which re-monitors and re-downloads it with a fresh retention clock.

## Error handling

- **404 on delete**: treated as already gone, the row is removed and cleanup continues
- **Unmonitor failure**: logged as a warning, file is still deleted, cleanup continues
- **Delete failure** (non-404): logged as an error, row is kept for retry on the next run, cleanup continues with remaining files

The cleanup job never aborts mid-run on a single file's failure.
