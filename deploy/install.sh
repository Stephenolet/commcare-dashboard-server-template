#!/usr/bin/env bash
# Install the dashboard on a Debian or Ubuntu server. Run from the repository folder with sudo.
set -euo pipefail

APP=/opt/indicator-dashboard
if [ "$(id -u)" -ne 0 ]; then echo "Run with sudo."; exit 1; fi
if [ ! -f .env ]; then echo "Create .env from .env.example first."; exit 1; fi

apt-get update
apt-get install -y python3-venv nginx apache2-utils

id dashboard >/dev/null 2>&1 || useradd --system --no-create-home --shell /usr/sbin/nologin dashboard
install -d -o root -g dashboard -m 750 "$APP"
cp -r server.py dashsrv config static fixtures requirements.txt "$APP"/
install -o root -g dashboard -m 640 .env "$APP/.env"
python3 -m venv "$APP/venv"
"$APP/venv/bin/pip" install --quiet -r "$APP/requirements.txt"

install -m 644 deploy/dashboard.service /etc/systemd/system/indicator-dashboard.service
install -m 644 deploy/nginx-dashboard.conf /etc/nginx/sites-available/indicator-dashboard
ln -sf /etc/nginx/sites-available/indicator-dashboard /etc/nginx/sites-enabled/indicator-dashboard

systemctl daemon-reload
systemctl enable --now indicator-dashboard
echo "Next: edit server_name in /etc/nginx/sites-available/indicator-dashboard,"
echo "create the password file (htpasswd), run nginx -t, reload nginx and add HTTPS with certbot."
