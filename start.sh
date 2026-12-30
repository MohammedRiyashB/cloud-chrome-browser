#!/bin/bash
set -euo pipefail

export PORT="${PORT:-10000}"
export DISPLAY=:0
BROWSER_USER="${BROWSER_USER:-browser}"

if [ -z "${BROWSER_PASSWORD:-}" ]; then
  echo "ERROR: Set BROWSER_PASSWORD in Render environment variables before starting."
  exit 1
fi

mkdir -p /config/chrome
htpasswd -Bbc /etc/nginx/.htpasswd "$BROWSER_USER" "$BROWSER_PASSWORD"

Xvfb :0 -screen 0 "${SCREEN_WIDTH:-1366}x${SCREEN_HEIGHT:-768}x24" -ac +extension RANDR >/tmp/xvfb.log 2>&1 &
sleep 2

fluxbox >/tmp/fluxbox.log 2>&1 &
sleep 1

# VNC is loopback-only. The public entry point is the authenticated HTTPS WebSocket proxy.
x11vnc -display :0 -forever -shared -localhost -rfbport 5900 -nopw -xkb -noxdamage >/tmp/x11vnc.log 2>&1 &
sleep 1

websockify --web=/opt/novnc 127.0.0.1:6080 127.0.0.1:5900 >/tmp/websockify.log 2>&1 &

google-chrome-stable \
  --no-sandbox \
  --disable-dev-shm-usage \
  --disable-gpu-sandbox \
  --no-first-run \
  --no-default-browser-check \
  --disable-default-apps \
  --disable-background-networking \
  --disable-component-update \
  --disable-sync \
  --start-maximized \
  --user-data-dir=/config/chrome \
  --password-store=basic \
  --disable-features=TranslateUI \
  about:blank >/tmp/chrome.log 2>&1 &

envsubst '$PORT' < /etc/nginx/templates/default.conf.template > /etc/nginx/conf.d/default.conf
exec nginx -g 'daemon off;'
