FROM debian:bookworm-slim
ENV DEBIAN_FRONTEND=noninteractive DISPLAY=:0 PORT=10000 PYTHONUNBUFFERED=1
RUN apt-get update && apt-get install -y --no-install-recommends \
 ca-certificates curl wget gnupg ffmpeg python3 python3-pip pulseaudio xdotool xvfb fluxbox nginx gettext-base procps \
 fonts-liberation fonts-noto-color-emoji dbus-x11 && \
 install -d -m 0755 /etc/apt/keyrings && \
 wget -qO- https://dl.google.com/linux/linux_signing_key.pub | gpg --dearmor -o /etc/apt/keyrings/google-chrome.gpg && \
 echo "deb [arch=amd64 signed-by=/etc/apt/keyrings/google-chrome.gpg] http://dl.google.com/linux/chrome/deb/ stable main" > /etc/apt/sources.list.d/google-chrome.list && \
 apt-get update && apt-get install -y --no-install-recommends google-chrome-stable && \
 pip3 install --break-system-packages --no-cache-dir websockets==14.2 && \
 rm -rf /var/lib/apt/lists/*
RUN mkdir -p /opt/app /config/chrome /run/nginx /var/log/nginx
COPY nginx.conf.template /etc/nginx/templates/default.conf.template
COPY login.html /opt/app/login.html
COPY viewer.html /opt/app/viewer.html
COPY auth_server.py /auth_server.py
COPY control_server.py /control_server.py
COPY start.sh /start.sh
RUN chmod +x /start.sh
EXPOSE 10000
VOLUME ["/config"]
CMD ["/start.sh"]
