#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
REPO_DIR="$(dirname "$SCRIPT_DIR")"
APP_DIR="~/Jelly-Budget"
SVC_USER="root"

echo "--- 1. Create service user ---"
id "$SVC_USER" &>/dev/null || useradd --system --no-create-home --shell /usr/sbin/nologin "$SVC_USER"

echo "--- 2. Copy app files ---"
mkdir -p "$APP_DIR"
cp "$REPO_DIR"/{config.py,sources.py,db.py,util.py,webhook_server.py,backfill.py,cleanup.py,requirements.txt,.env.example} "$APP_DIR/"
cp "$SCRIPT_DIR/media-cleanup.service" /etc/systemd/system/
chown -R "$SVC_USER":"$SVC_USER" "$APP_DIR"

echo "--- 3. Create venv + install deps ---"
python3 -m venv "$APP_DIR/.venv"
"$APP_DIR/.venv/bin/pip" install --quiet --upgrade pip
"$APP_DIR/.venv/bin/pip" install --quiet -r "$APP_DIR/requirements.txt"

echo "--- 4. .env ---"
if [ -f "$REPO_DIR/.env" ]; then
    cp "$REPO_DIR/.env" "$APP_DIR/.env"
    echo "  Copied .env from repo."
elif [ ! -f "$APP_DIR/.env" ]; then
    cp "$APP_DIR/.env.example" "$APP_DIR/.env"
    echo "  !! EDIT $APP_DIR/.env with your real values before starting the service."
fi
chmod 600 "$APP_DIR/.env"
chown "$SVC_USER":"$SVC_USER" "$APP_DIR/.env"

echo "--- 5. Install systemd service ---"
systemctl daemon-reload
systemctl enable media-cleanup

echo "--- 6. Install cron job (daily 3 AM) ---"
CRON_LINE="0 3 * * * $SVC_USER cd $APP_DIR && .venv/bin/python cleanup.py --apply >> /var/log/media-cleanup-cron.log 2>&1"
echo "$CRON_LINE" > /etc/cron.d/media-cleanup
chmod 644 /etc/cron.d/media-cleanup

echo ""
echo "--- Done ---"
echo "  1. Edit $APP_DIR/.env"
echo "  2. Seed existing files:"
echo "       cd $APP_DIR && sudo -u $SVC_USER .venv/bin/python backfill.py"
echo "  3. systemctl start media-cleanup"
echo "  4. curl http://localhost:8000/health"
echo "  5. Add webhooks in Sonarr/Radarr > Settings > Connect:"
echo "       Sonarr: http://<server-ip>:8000/sonarr/webhook"
echo "       Radarr: http://<server-ip>:8000/radarr/webhook"
echo "       Trigger: On Import + On Upgrade"
