#!/usr/bin/env bash
set -euo pipefail

APP_DIR="/opt/media-cleanup"
SVC_USER="media-cleanup"

echo "--- 1. Create service user ---"
id "$SVC_USER" &>/dev/null || useradd --system --no-create-home --shell /usr/sbin/nologin "$SVC_USER"

echo "--- 2. Copy app files ---"
mkdir -p "$APP_DIR"
cp -r config.py sources.py db.py util.py webhook_server.py backfill.py cleanup.py requirements.txt "$APP_DIR/"
chown -R "$SVC_USER":"$SVC_USER" "$APP_DIR"

echo "--- 3. Create venv + install deps ---"
python3 -m venv "$APP_DIR/.venv"
"$APP_DIR/.venv/bin/pip" install --quiet --upgrade pip
"$APP_DIR/.venv/bin/pip" install --quiet -r "$APP_DIR/requirements.txt"

echo "--- 4. .env ---"
if [ ! -f "$APP_DIR/.env" ]; then
    cp .env.example "$APP_DIR/.env"
    chown "$SVC_USER":"$SVC_USER" "$APP_DIR/.env"
    chmod 600 "$APP_DIR/.env"
    echo "  !! EDIT $APP_DIR/.env with your real values before starting the service."
fi

echo "--- 5. Install systemd service ---"
cp deploy/media-cleanup.service /etc/systemd/system/
systemctl daemon-reload
systemctl enable media-cleanup

echo "--- 6. Install cron job (daily 3 AM) ---"
CRON_LINE="0 3 * * * $SVC_USER cd $APP_DIR && .venv/bin/python cleanup.py --apply >> /var/log/media-cleanup-cron.log 2>&1"
echo "$CRON_LINE" > /etc/cron.d/media-cleanup
chmod 644 /etc/cron.d/media-cleanup

echo "--- 7. Seed existing files ---"
echo "  Run this once after filling in .env:"
echo "    cd $APP_DIR && sudo -u $SVC_USER .venv/bin/python backfill.py"

echo ""
echo "--- Done ---"
echo "  1. Edit $APP_DIR/.env"
echo "  2. Run the backfill (see above)"
echo "  3. systemctl start media-cleanup"
echo "  4. curl http://localhost:8000/health"
echo "  5. Add webhooks in Sonarr/Radarr → Settings → Connect:"
echo "       Sonarr: http://<lxc-ip>:8000/sonarr/webhook"
echo "       Radarr: http://<lxc-ip>:8000/radarr/webhook"
echo "       Trigger: On Import + On Upgrade"
