FROM debian:bookworm-slim

ENV DEBIAN_FRONTEND=noninteractive
ENV DISPLAY=:0
ENV PORT=10000

RUN apt-get update && apt-get install -y --no-install-recommends \
    ca-certificates curl wget gnupg tar python3 x11vnc xvfb fluxbox websockify nginx gettext-base \
    fonts-liberation fonts-noto-color-emoji dbus-x11 \
    && install -d -m 0755 /etc/apt/keyrings \
    && wget -qO- https://dl.google.com/linux/linux_signing_key.pub | gpg --dearmor -o /etc/apt/keyrings/google-chrome.gpg \
    && echo "deb [arch=amd64 signed-by=/etc/apt/keyrings/google-chrome.gpg] http://dl.google.com/linux/chrome/deb/ stable main" > /etc/apt/sources.list.d/google-chrome.list \
    && apt-get update \
    && apt-get install -y --no-install-recommends google-chrome-stable \
    && mkdir -p /opt/novnc \
    && wget -qO /tmp/novnc-legacy.tar.gz https://github.com/novnc/noVNC/archive/refs/tags/v1.0.0.tar.gz \
    && tar -xzf /tmp/novnc-legacy.tar.gz --strip-components=1 -C /opt/novnc \
    && test -f /opt/novnc/vnc_lite.html \
    && test -f /opt/novnc/vendor/promise.js \
    && rm -f /tmp/novnc-legacy.tar.gz \
    && mkdir -p /opt/modern \
    && wget -qO /tmp/novnc-modern.tar.gz https://github.com/novnc/noVNC/archive/refs/tags/v1.7.0.tar.gz \
    && tar -xzf /tmp/novnc-modern.tar.gz --strip-components=1 -C /opt/modern \
    && test -f /opt/modern/vnc.html \
    && test -f /opt/modern/app/ui.js \
    && test -f /opt/modern/core/rfb.js \
    && rm -f /tmp/novnc-modern.tar.gz \
    && rm -rf /var/lib/apt/lists/*

RUN mkdir -p /config/chrome /run/nginx /var/log/nginx
COPY nginx.conf.template /etc/nginx/templates/default.conf.template
COPY start.sh /start.sh
COPY login.html /opt/novnc/login.html
COPY auth_server.py /auth_server.py
# Install the Tizen-compatible viewer and touch bridge into the actual image.
COPY vnc_lite.html /opt/novnc/vnc_lite.html
COPY core/input/mouse.js /opt/novnc/core/input/mouse.js
COPY modern/core/input/gesturehandler.js /opt/modern/core/input/gesturehandler.js
COPY modern-defaults.json /opt/modern/defaults.json
RUN chmod +x /start.sh

EXPOSE 10000
VOLUME ["/config"]

CMD ["/start.sh"]
