FROM debian:bookworm-slim

ENV DEBIAN_FRONTEND=noninteractive
ENV DISPLAY=:0
ENV PORT=10000
ENV BROWSER_USER=browser

RUN apt-get update && apt-get install -y --no-install-recommends \
    ca-certificates curl wget gnupg x11vnc xvfb fluxbox novnc websockify nginx apache2-utils gettext-base fonts-liberation fonts-noto-color-emoji dbus-x11 \
    && install -d -m 0755 /etc/apt/keyrings \
    && wget -qO- https://dl.google.com/linux/linux_signing_key.pub | gpg --dearmor -o /etc/apt/keyrings/google-chrome.gpg \
    && echo "deb [arch=amd64 signed-by=/etc/apt/keyrings/google-chrome.gpg] http://dl.google.com/linux/chrome/deb/ stable main" > /etc/apt/sources.list.d/google-chrome.list \
    && apt-get update && apt-get install -y --no-install-recommends google-chrome-stable \
    && rm -rf /var/lib/apt/lists/*

RUN mkdir -p /config/chrome /run/nginx /var/log/nginx
COPY nginx.conf.template /etc/nginx/templates/default.conf.template
COPY start.sh /start.sh
COPY index.html /usr/share/novnc/index.html
RUN chmod +x /start.sh

EXPOSE 10000
VOLUME ["/config"]

CMD ["/start.sh"]
