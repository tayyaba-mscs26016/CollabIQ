#!/usr/bin/env bash
# CollabIQ on an online server (Ubuntu 22.04 / 24.04), always on, with a fixed https link.
#
#   sudo bash collabiq/server/setup-server.sh <your-domain> <your-email> [--import collabiq.db]
#
#   <your-domain>  e.g. collabiq-tayyaba.centralindia.cloudapp.azure.com (the VM's DNS name)
#   <your-email>   the email of YOUR CollabIQ account: it may change the Gemini key from the web
#   --import FILE  optional: start with the database copied from your laptop (%APPDATA%\CollabIQ\collabiq.db)
#
# Run it again after unzipping a newer collabiq.zip to update the app: your data is kept.
set -euo pipefail

DOMAIN="${1:-}"; ADMIN="${2:-}"; IMPORT=""
if [[ "${3:-}" == "--import" ]]; then IMPORT="${4:-}"; fi
if [[ -z "$DOMAIN" || -z "$ADMIN" ]]; then
  echo "Usage: sudo bash setup-server.sh <your-domain> <your-email> [--import collabiq.db]"; exit 1
fi
[[ $EUID -eq 0 ]] || { echo "Please run with sudo."; exit 1; }

SRC="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"     # the unzipped collabiq folder
APP=/opt/collabiq
DATA=/var/lib/collabiq
ENVF="$DATA/.env"
say() { printf '\n\033[1;35m==> %s\033[0m\n' "$*"; }

say "1/8  System packages"
export DEBIAN_FRONTEND=noninteractive
apt-get update -y -q
apt-get install -y -q python3 python3-venv python3-pip sqlite3 rsync curl gnupg debian-keyring debian-archive-keyring apt-transport-https

say "2/8  Swap memory (small servers have 1 GB RAM)"
if ! swapon --show | grep -q .; then
  fallocate -l 2G /swapfile && chmod 600 /swapfile && mkswap /swapfile >/dev/null && swapon /swapfile
  grep -q '^/swapfile' /etc/fstab || echo '/swapfile none swap sw 0 0' >> /etc/fstab
  echo "2 GB swap added"
else echo "swap already present"; fi

say "3/8  Caddy (web server with free automatic https)"
if ! command -v caddy >/dev/null; then
  curl -1sLf 'https://dl.cloudsmith.io/public/caddy/stable/gpg.key' | gpg --dearmor --yes -o /usr/share/keyrings/caddy-stable-archive-keyring.gpg
  curl -1sLf 'https://dl.cloudsmith.io/public/caddy/stable/debian.deb.txt' > /etc/apt/sources.list.d/caddy-stable.list
  apt-get update -y -q && apt-get install -y -q caddy
fi

say "4/8  App files -> $APP"
id collabiq >/dev/null 2>&1 || useradd --system --home "$DATA" --shell /usr/sbin/nologin collabiq
mkdir -p "$APP" "$DATA/media" "$DATA/backups"
rsync -a --delete \
  --exclude '.venv*' --exclude '__pycache__' --exclude '.env' --exclude '*.db' --exclude 'tests' \
  --exclude 'logs' --exclude 'certs' --exclude 'media' --exclude 'tools' --exclude 'collabiq.lock' \
  "$SRC/backend/" "$APP/backend/"
mkdir -p "$APP/frontend" && rsync -a --delete "$SRC/frontend/dist/" "$APP/frontend/dist/"

say "5/8  Python packages (a few minutes the first time)"
[[ -x "$APP/venv/bin/python" ]] || python3 -m venv "$APP/venv"
"$APP/venv/bin/pip" install -q --upgrade pip
grep -v '^pytest' "$APP/backend/requirements.txt" > /tmp/collabiq-req.txt
"$APP/venv/bin/pip" install -q -r /tmp/collabiq-req.txt

say "6/8  Settings ($ENVF)"
setkey() {   # setkey NAME VALUE  - add or replace one line in the .env file
  touch "$ENVF"
  if grep -q "^$1=" "$ENVF"; then sed -i "s|^$1=.*|$1=$2|" "$ENVF"; else echo "$1=$2" >> "$ENVF"; fi
}
[[ -f "$ENVF" ]] || echo "# CollabIQ server settings - keep this file private" > "$ENVF"
grep -q '^JWT_SECRET=' "$ENVF" || setkey JWT_SECRET "$(python3 -c 'import secrets; print(secrets.token_urlsafe(48))')"
setkey DB_PATH "$DATA/collabiq.db"
setkey MEDIA_DIR "$DATA/media"
setkey FRONTEND_DIST "$APP/frontend/dist"
setkey SEED_DEMO_DATA false
setkey ADMIN_EMAILS "$ADMIN"
setkey CORS_ORIGINS "https://$DOMAIN"
if ! grep -q '^GEMINI_API_KEY=.\+' "$ENVF"; then
  if [[ -t 0 ]]; then
    read -r -s -p "Gemini API key (paste it, or press Enter to add it later in the app): " KEY; echo
    if [[ -n "${KEY// /}" ]]; then setkey GEMINI_API_KEY "${KEY// /}"; fi
  fi
fi
if [[ -n "$IMPORT" && ! -f "$DATA/collabiq.db" ]]; then
  cp "$IMPORT" "$DATA/collabiq.db" && echo "imported $IMPORT"
  # the demo password is public: remove the demo projects and lock the demo accounts on an internet server
  sqlite3 "$DATA/collabiq.db" "PRAGMA foreign_keys=ON; DELETE FROM projects WHERE is_demo = 1; UPDATE users SET password_hash = 'disabled' WHERE is_demo = 1;"
  echo "demo projects removed, demo accounts locked"
fi
chown -R collabiq:collabiq "$DATA"
chmod 600 "$ENVF"

say "7/8  Background service + https"
cat > /etc/systemd/system/collabiq.service <<EOF
[Unit]
Description=CollabIQ
After=network-online.target
Wants=network-online.target

[Service]
User=collabiq
Group=collabiq
WorkingDirectory=$APP/backend
Environment=ENV_PATH=$ENVF
Environment=PYTHONUNBUFFERED=1
ExecStart=$APP/venv/bin/uvicorn app.main:app --host 127.0.0.1 --port 8799 --workers 1
Restart=always
RestartSec=3

[Install]
WantedBy=multi-user.target
EOF
cat > /etc/caddy/Caddyfile <<EOF
$DOMAIN {
    encode gzip
    request_body {
        max_size 30MB
    }
    reverse_proxy 127.0.0.1:8799
}
EOF
systemctl daemon-reload
systemctl enable --now collabiq >/dev/null
systemctl restart collabiq
systemctl reload caddy 2>/dev/null || systemctl restart caddy
if command -v ufw >/dev/null && ufw status | grep -q active; then ufw allow 80/tcp >/dev/null; ufw allow 443/tcp >/dev/null; fi

say "8/8  Daily backup (last 14 days kept in $DATA/backups)"
cat > /etc/cron.daily/collabiq-backup <<EOF
#!/bin/sh
sqlite3 $DATA/collabiq.db ".backup '$DATA/backups/collabiq-\$(date +%F).db'"
tar -czf $DATA/backups/media-\$(date +%F).tgz -C $DATA media 2>/dev/null
find $DATA/backups -type f -mtime +14 -delete
EOF
chmod +x /etc/cron.daily/collabiq-backup

for i in $(seq 1 40); do
  curl -fs http://127.0.0.1:8799/api/health >/dev/null && break; sleep 2
done
if curl -fs http://127.0.0.1:8799/api/health >/dev/null; then
  printf '\n\033[1;32mCollabIQ is running:  https://%s\033[0m\n' "$DOMAIN"
  echo "Open it, Register with $ADMIN (that account can set the Gemini key), create your project and invite people from Team."
  echo "If the page does not open: in Azure, allow ports 80 and 443 (Networking) and check the DNS name."
else
  echo "CollabIQ did not start. Show the error with:  sudo journalctl -u collabiq -n 60 --no-pager"; exit 1
fi
