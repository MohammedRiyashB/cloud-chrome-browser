#!/bin/bash
set -euo pipefail
export PORT="${PORT:-10000}"
export DISPLAY=:0

if [ -z "${BROWSER_PASSWORD:-}" ]; then
  echo "ERROR: Set BROWSER_PASSWORD in Render environment variables."
  exit 1
fi

mkdir -p /config/chrome
python3 /auth_server.py >/tmp/auth.log 2>&1 &
AUTH_PID=$!
sleep 1
kill -0 "$AUTH_PID"

Xvfb :0 -screen 0 "${SCREEN_WIDTH:-1366}x${SCREEN_HEIGHT:-768}x24" -ac +extension RANDR >/tmp/xvfb.log 2>&1 &
sleep 2
fluxbox >/tmp/fluxbox.log 2>&1 &
sleep 1

x11vnc -display :0 -forever -shared -listen 127.0.0.1 -localhost -rfbport 5900 -nopw -xkb -wait 10 -wait_ui 2 -setdefer 2 >/tmp/x11vnc.log 2>&1 &
sleep 1
websockify --web=/opt/novnc 127.0.0.1:6080 127.0.0.1:5900 >/tmp/websockify.log 2>&1 &
sleep 1

# Open GeForce NOW as the only start page in the existing remote Chromium session.
# Rendering is software-backed on this Render service; no GPU is assumed.
google-chrome-stable \
  --no-sandbox \
  --disable-dev-shm-usage \
  --no-first-run \
  --no-default-browser-check \
  --disable-default-apps \
  --disable-background-networking \
  --disable-component-update \
  --disable-sync \
  --disable-renderer-backgrounding \
  --disable-background-timer-throttling \
  --disable-backgrounding-occluded-windows \
  --enable-gpu \
  --ignore-gpu-blocklist \
  --use-gl=angle \
  --use-angle=swiftshader \
  --autoplay-policy=no-user-gesture-required \
  --force-device-scale-factor=1 \
  --window-size=${SCREEN_WIDTH:-1366},${SCREEN_HEIGHT:-768} \
  --start-maximized \
  --user-data-dir=/config/chrome \
  --password-store=basic \
  --disable-features=TranslateUI \
  https://play.geforcenow.com/mall/ >/tmp/chrome.log 2>&1 &

envsubst '$PORT' < /etc/nginx/templates/default.conf.template > /etc/nginx/conf.d/default.conf
nginx -g 'daemon off;'
