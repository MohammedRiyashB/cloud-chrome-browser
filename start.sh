#!/bin/bash
set -euo pipefail
export PORT="${PORT:-10000}" DISPLAY=:0 PULSE_SERVER=unix:/tmp/pulse-native
: "${BROWSER_PASSWORD:?Set BROWSER_PASSWORD in Render environment variables}"

LOGS=(/tmp/auth.log /tmp/xvfb.log /tmp/fluxbox.log /tmp/pulse.log /tmp/pulse-module.log /tmp/pulse-info.log /tmp/pulse-sinks.log /tmp/control.log /tmp/chrome.log)
touch "${LOGS[@]}"
tail -n +1 -F "${LOGS[@]}" &
LOG_TAIL_PID=$!
trap 'kill "$LOG_TAIL_PID" 2>/dev/null || true' EXIT

echo "[startup] Starting Cloud Chrome browser services"
mkdir -p /config/chrome /run/nginx

if pgrep -f 'python3 /auth_server.py' >/dev/null 2>&1; then
  echo "[startup] Reusing existing authentication server"
else
  python3 /auth_server.py >/tmp/auth.log 2>&1 &
  AUTH_PID=$!
  sleep 1
  if ! kill -0 "$AUTH_PID" 2>/dev/null; then
    cat /tmp/auth.log
    exit 1
  fi
  echo "[startup] Authentication server ready"
fi

if pgrep -x Xvfb >/dev/null 2>&1; then
  XVFB_PID="$(pgrep -o -x Xvfb)"
  echo "[startup] Reusing existing Xvfb display :0 (pid ${XVFB_PID})"
else
  rm -f /tmp/.X0-lock /tmp/.X11-unix/X0
  Xvfb :0 -screen 0 "${SCREEN_WIDTH:-1366}x${SCREEN_HEIGHT:-768}x24" -ac +extension RANDR >/tmp/xvfb.log 2>&1 &
  XVFB_PID=$!
  sleep 2
  if ! kill -0 "$XVFB_PID" 2>/dev/null; then
    cat /tmp/xvfb.log
    exit 1
  fi
  echo "[startup] Virtual display ready"
fi

if pgrep -x fluxbox >/dev/null 2>&1; then
  echo "[startup] Reusing existing window manager"
else
  fluxbox >/tmp/fluxbox.log 2>&1 &
  sleep 1
  echo "[startup] Window manager started"
fi

if ! grep -q 'socket=/tmp/pulse-native' /etc/pulse/system.pa; then
  printf '\nload-module module-native-protocol-unix auth-anonymous=1 socket=/tmp/pulse-native\nload-module module-null-sink sink_name=cloudsink sink_properties=device.description=CloudAudio\n' >> /etc/pulse/system.pa
fi

if pactl info >/tmp/pulse-info.log 2>&1; then
  echo "[startup] Reusing existing PulseAudio daemon"
else
  pkill -TERM -x pulseaudio 2>/dev/null || true
  sleep 1
  rm -f /tmp/pulse-native
  pulseaudio --system --disallow-exit --daemonize=yes --exit-idle-time=-1 --log-target=stderr >/tmp/pulse.log 2>&1 || echo "[startup] PulseAudio daemon start returned non-zero"
  sleep 2
  if ! pactl info >/tmp/pulse-info.log 2>&1; then
    echo "[startup] ERROR: PulseAudio client connection failed"
    cat /tmp/pulse-info.log
  fi
fi

if ! pactl list short sinks 2>/dev/null | awk '$2=="cloudsink"{found=1} END{exit !found}'; then
  pactl load-module module-null-sink sink_name=cloudsink sink_properties=device.description=CloudAudio >/tmp/pulse-module.log 2>&1 || true
fi
pactl set-default-sink cloudsink >>/tmp/pulse-info.log 2>&1 || true
pactl list short sinks >/tmp/pulse-sinks.log 2>&1 || true
echo "[startup] PulseAudio setup checked; cloudsink monitor is required by FFmpeg"

# Remove stale encoders left by the previous WebSocket handler.
pkill -TERM -x ffmpeg 2>/dev/null || true
sleep 1
pkill -TERM -f 'python3 /control_server.py' 2>/dev/null || true
sleep 1
python3 /control_server.py >/tmp/control.log 2>&1 &
CONTROL_PID=$!
sleep 1
if ! kill -0 "$CONTROL_PID" 2>/dev/null; then
  cat /tmp/control.log
  exit 1
fi
echo "[startup] Updated WebSocket media/input server process started"

if pgrep -f 'google-chrome-stable.*--user-data-dir=/config/chrome' >/dev/null 2>&1; then
  echo "[startup] Reusing existing Chromium browser"
else
  google-chrome-stable \
   --no-sandbox --disable-dev-shm-usage --no-first-run --no-default-browser-check \
   --disable-background-networking --disable-component-update --disable-sync \
   --disable-renderer-backgrounding --disable-background-timer-throttling \
   --disable-backgrounding-occluded-windows --enable-gpu --ignore-gpu-blocklist \
   --use-gl=angle --use-angle=swiftshader --autoplay-policy=no-user-gesture-required \
   --force-device-scale-factor=1 --window-size="${SCREEN_WIDTH:-1366},${SCREEN_HEIGHT:-768}" \
   --start-maximized --user-data-dir=/config/chrome --password-store=basic \
   --disable-features=TranslateUI https://play.geforcenow.com/mall/ >/tmp/chrome.log 2>&1 &
  CHROME_PID=$!
  echo "[startup] Chromium launched (pid ${CHROME_PID})"
fi

envsubst '$PORT' < /etc/nginx/templates/default.conf.template > /etc/nginx/conf.d/default.conf
if pgrep -x nginx >/dev/null 2>&1; then
  nginx -s quit >/dev/null 2>&1 || true
  sleep 1
fi
echo "[startup] Starting nginx on port ${PORT}"
exec nginx -g 'daemon off;'
