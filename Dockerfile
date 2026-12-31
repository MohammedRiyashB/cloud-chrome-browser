FROM python:3.15.3-slim-bookworm
ENV PYTHONUNBUFFERED=1 PORT=10000
WORKDIR /app
COPY requirements-relay.txt .
RUN pip install --no-cache-dir -r requirements-relay.txt
COPY relay_server.py /app/relay_server.py
COPY login.html /app/login.html
COPY controller.html /app/controller.html
COPY gamepad-test.html /app/gamepad-test.html
EXPOSE 10000
CMD ["sh","-c","exec uvicorn relay_server:app --host 0.0.0.0 --port $PORT --workers 1 --no-access-log"]
