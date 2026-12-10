# Emotion Detector: FastAPI backend + React UI. The CNN runs with LiteRT (models/emotion_model.tflite),
# so the image has no TensorFlow and the server needs ~260 MB RAM.
# Build:  docker build -t emotion-detector .
# Run:    docker run -p 8000:8000 -v mood-data:/data -e TELEGRAM_BOT_TOKEN=... -e ALLOWED_TELEGRAM_IDS=... emotion-detector

# ---- 1) Build the React UI
FROM node:20-slim AS web
WORKDIR /web
COPY web/package.json web/package-lock.json ./
RUN npm ci
COPY web/ ./
RUN npm run build

# ---- 2) Python runtime
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    EMOTION_BACKEND=tflite \
    FACE_DETECTOR=haar \
    DATA_DIR=/data \
    REQUIRE_TELEGRAM_AUTH=1 \
    PORT=8000

# libglib2.0-0 is needed by OpenCV even in its headless build
RUN apt-get update && apt-get install -y --no-install-recommends libglib2.0-0 \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app
COPY requirements-server.txt .
RUN pip install --no-cache-dir -r requirements-server.txt

COPY config.py database.py detector.py server.py telegram_auth.py ./
# Only the files the server reads (the 21 MB .keras training file is not needed here).
COPY models/emotion_model.tflite models/metrics.json models/confusion_matrix.png ./models/
COPY --from=web /web/dist ./web/dist

# The mood log (SQLite) lives here: mount a persistent volume/disk at /data.
# Runs as the image's default user so platform-mounted disks (e.g. Render) are always writable.
RUN mkdir -p /data
VOLUME ["/data"]

EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s --start-period=60s \
    CMD python -c "import os,urllib.request; urllib.request.urlopen(f'http://127.0.0.1:{os.environ.get(\"PORT\",\"8000\")}/healthz')"

CMD ["sh", "-c", "uvicorn server:app --host 0.0.0.0 --port ${PORT} --workers 1 --proxy-headers --forwarded-allow-ips='*'"]
