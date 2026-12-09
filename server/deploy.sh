#!/bin/bash
# Deploy the leaderboard backend on a Debian/Ubuntu host with nginx.
# Usage: sudo APP_DIR=/opt/planewar NGINX_SITE=/etc/nginx/sites-enabled/default ./deploy.sh
set -e
APP_DIR="${APP_DIR:-/opt/planewar}"
NGINX_SITE="${NGINX_SITE:-/etc/nginx/sites-enabled/default}"

mkdir -p "$APP_DIR"
cp "$(dirname "$0")/board.py" "$APP_DIR/board.py"
sed "s|/opt/planewar|$APP_DIR|g" "$(dirname "$0")/planewar-board.service" > /etc/systemd/system/planewar-board.service
systemctl daemon-reload
systemctl enable --now planewar-board
sleep 1
echo "service active: $(systemctl is-active planewar-board)"

python3 - "$NGINX_SITE" "$(dirname "$0")/nginx-planewar.conf" <<'PYEOF'
import sys
site_path, snippet_path = sys.argv[1], sys.argv[2]
conf = open(site_path).read()
snippet = open(snippet_path).read().strip()
if 'location /api/planewar/' in conf:
    print('nginx location already present, skipping insert')
else:
    anchor = conf.index('location / {')
    close = conf.index('}', conf.index('{', anchor)) + 1
    conf = conf[:close] + '\n    ' + snippet.replace('\n', '\n    ') + '\n' + conf[close:]
    open(site_path, 'w').write(conf)
    print('nginx location inserted')
PYEOF
nginx -t
systemctl reload nginx
echo DEPLOY-OK
curl -s http://127.0.0.1:18811/api/planewar/health; echo
