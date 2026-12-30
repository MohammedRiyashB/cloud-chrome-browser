#!/bin/bash
set -euo pipefail

: "${PORT:=10000}"
: "${BROWSER_USER:=browser}"
if [ -z "${BROWSER_PASSWORD:-}" ]; then
  echo "ERROR: Set BROWSER_PASSWORD in Render environment variables before starting."
  exit 1
fi

mkdir -p /config/chrome
htpasswd -bc /etc/nginx/.htpasswd "$BROWSER_USER" "$BROWSER_PASSWORD"

export DISPLAY=:0
Xvfb :0 -screen 0 "${SCREEN_WIDTH:-1600}x${SCREEN_HEIGHT:-900}x24" -ac +extension RANDR >/tmp/xvfb.log 2>&1 &
sleep 2
fluxbox >/tmp/fluxbox.log 2>&1 &
sleep 1
x11vnc -display :0 -forever -shared -rfbport 5900 -nopw -xkb -noxdamage >/tmp/x11vnc.log 2>&1 &
websockify --web=/usr/share/novnc 127.0.0.1:6080 127.0.0.1:5900 >/tmp/websockify.log 2>&1 &

google-chrome-stable \
  --no-sandbox \
  --disable-dev-shm-usage \
  --disable-gpu-sandbox \
  --no-first-run \
  --no-default-browser-check \
  --start-maximized \
  --user-data-dir=/config/chrome \
  --password-store=basic \
  --disable-features=TranslateUI \
  about:blank >/tmp/chrome.log 2>&1 &

envsubst '$PORT' < /etc/nginx/templates/default.conf.template > /etc/nginx/conf.d/default.conf
nginx -g 'daemon off;'
