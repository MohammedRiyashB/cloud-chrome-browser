FROM python:3.12-slim-bookworm

ENV DEBIAN_FRONTEND=noninteractive \
    PYTHONUNBUFFERED=1 \
    PORT=10000 \
    PULSE_ALLOW_RUNNING_AS_ROOT=1 \
    PULSE_SERVER=unix:/run/pulse/native

RUN apt-get update && apt-get install -y --no-install-recommends \
    chromium pulseaudio pulseaudio-utils xvfb ca-certificates \
    fonts-liberation fonts-noto-color-emoji \
    libnss3 libatk1.0-0 libatk-bridge2.0-0 libcups2 libdrm2 libdbus-1-3 \
    libxkbcommon0 libxcomposite1 libxdamage1 libxfixes3 libxrandr2 libgbm1 \
    libasound2 libatspi2.0-0 libxshmfence1 libglib2.0-0 \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app
COPY requirements.txt /app/requirements.txt
RUN pip install --no-cache-dir -r /app/requirements.txt
COPY server.py /app/server.py
COPY login.html /app/login.html

EXPOSE 10000
CMD ["sh","-c","exec uvicorn server:app --host 0.0.0.0 --port $PORT --workers 1 --no-access-log"]
