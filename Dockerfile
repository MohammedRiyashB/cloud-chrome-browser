FROM python:3.12-slim

ENV PYTHONUNBUFFERED=1 PORT=10000
WORKDIR /app

COPY requirements-cloudpc.txt .
RUN pip install --no-cache-dir -r requirements-cloudpc.txt

COPY cloudpc ./cloudpc

EXPOSE 10000
CMD ["sh", "-c", "exec uvicorn cloudpc.control_plane:app --host 0.0.0.0 --port ${PORT:-10000} --workers 1"]
