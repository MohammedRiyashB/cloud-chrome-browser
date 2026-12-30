#!/bin/bash
set -euo pipefail
export PORT="${PORT:-10000}" DISPLAY=:0
: "${BROWSER_PASSWORD:?Set BROWSER_PASSWORD in Render environment variables}"

LOGS=(/tmp/auth.log /tmp/xvfb.log /tmp/fluxbox.log /tmp/pulse.log /tmp/pulse-module.log /tmp/pulse-info.log /tmp/pulse-sinks.log /tmp/control.log /tmp/chrome.log)
touch "${LOGS[@]}"
tail -n +1 -F "${LOGS[@]}" &
LOG_TAIL_PID=$!
trap 'kill "$LOG_TAIL_PID" 2>/dev/null || true' EXIT

echo "[startup] Starting Cloud Chrome browser services"
mkdir -p /config/chrome /run/nginx

python3 /auth_server.py >/tmp/auth.log 2>&1 &
AUTH_PID=$!
sleep 1
kill -0 "$AUTH_PID"
echo "[startup] Authentication server ready"

Xvfb :0 -screen 0 "${SCREEN_WIDTH:-1366}x${SCREEN_HEIGHT:-768}x24" -ac +extension RANDR >/tmp/xvfb.log 2>&1 &
XVFB_PID=$!
sleep 2
kill -0 "$XVFB_PID"
echo "[startup] Virtual display ready"

fluxbox >/tmp/fluxbox.log 2>&1 &
sleep 1
echo "[startup] Window manager started"

# System-wide PulseAudio requires an authorized native-protocol socket.
# The socket is local to this container; anonymous access avoids the
# default system-mode pulse-access group/cookie rejection for root clients.
printf '\nload-module module-native-protocol-unix auth-anonymous=1 socket=/tmp/pulse-native\nload-module module-null-sink sink_name=cloudsink sink_properties=device.description=CloudAudio\n' >> /etc/pulse/system.pa
pulseaudio --system --disallow-exit --daemonize=yes --exit-idle-time=-1 --log-target=stderr >/tmp/pulse.log 2>&1 || echo "[startup] PulseAudio daemon start returned non-zero"
sleep 2
export PULSE_SERVER=unix:/tmp/pulse-native
if pactl info >/tmp/pulse-info.log 2>&1; then
  pactl set-default-sink cloudsink >>/tmp/pulse-info.log 2>&1 || true
  pactl list short sinks >/tmp/pulse-sinks.log 2>&1 || true
  echo "[startup] PulseAudio ready; cloudsink monitor should be available"
else
  echo "[startup] ERROR: PulseAudio client connection failed"
  cat /tmp/pulse-info.log
fi

python3 /control_server.py >/tmp/control.log 2>&1 &
CONTROL_PID=$!
sleep 1
kill -0 "$CONTROL_PID"
echo "[startup] WebSocket media/input server process started"

google-chrome-stable \
 --no-sandbox --disable-dev-shm-usage --no-first-run --no-default-browser-check \
 --disable-background-networking --disable-component-update --disable-sync \
 --disable-renderer-backgrounding --disable-background-timer-throttling \
 --disable-backgrounding-occluded-windows --enable-gpu --ignore-gpu-blocklist \
 --use-gl=angle --use-angle=swiftshader --autoplay-policy=no-user-gesture-required \
 --force-device-scale-factor=1 --window-size=${SCREEN_WIDTH:-1366},${SCREEN_HEIGHT:-768} \
 --start-maximized --user-data-dir=/config/chrome --password-store=basic \
 --disable-features=TranslateUI https://play.geforcenow.com/mall/ >/tmp/chrome.log 2>&1 &
CHROME_PID=$!
echo "[startup] Chromium launched (pid $CHROME_PID)"

envsubst '$PORT' < /etc/nginx/templates/default.conf.template > /etc/nginx/conf.d/default.conf
echo "[startup] Starting nginx on port $PORT"
exec nginx -g 'daemon off;'
