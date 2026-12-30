#!/bin/bash
set -euo pipefail
export PORT="${PORT:-10000}" DISPLAY=:0
: "${BROWSER_PASSWORD:?Set BROWSER_PASSWORD in Render environment variables}"
mkdir -p /config/chrome /run/nginx
python3 /auth_server.py >/tmp/auth.log 2>&1 &
AUTH_PID=$!
sleep 1
kill -0 "$AUTH_PID"
Xvfb :0 -screen 0 "${SCREEN_WIDTH:-1366}x${SCREEN_HEIGHT:-768}x24" -ac +extension RANDR >/tmp/xvfb.log 2>&1 &
sleep 2
fluxbox >/tmp/fluxbox.log 2>&1 &
sleep 1
pulseaudio --system --disallow-exit --daemonize=yes --exit-idle-time=-1 --log-target=stderr >/tmp/pulse.log 2>&1 || true
sleep 1
pactl load-module module-null-sink sink_name=cloudsink sink_properties=device.description=CloudAudio >/tmp/pulse-module.log 2>&1 || true
pactl set-default-sink cloudsink >/dev/null 2>&1 || true
python3 /control_server.py >/tmp/control.log 2>&1 &
CONTROL_PID=$!
sleep 1
kill -0 "$CONTROL_PID"
google-chrome-stable \
 --no-sandbox --disable-dev-shm-usage --no-first-run --no-default-browser-check \
 --disable-background-networking --disable-component-update --disable-sync \
 --disable-renderer-backgrounding --disable-background-timer-throttling \
 --disable-backgrounding-occluded-windows --enable-gpu --ignore-gpu-blocklist \
 --use-gl=angle --use-angle=swiftshader --autoplay-policy=no-user-gesture-required \
 --force-device-scale-factor=1 --window-size=${SCREEN_WIDTH:-1366},${SCREEN_HEIGHT:-768} \
 --start-maximized --user-data-dir=/config/chrome --password-store=basic \
 --disable-features=TranslateUI https://play.geforcenow.com/mall/ >/tmp/chrome.log 2>&1 &
envsubst '$PORT' < /etc/nginx/templates/default.conf.template > /etc/nginx/conf.d/default.conf
nginx -g 'daemon off;'
