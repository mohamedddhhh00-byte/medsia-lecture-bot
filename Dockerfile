# Render build: the bot without the local Bot API server.
# The full Dockerfile builds telegram-bot-api from source (for 300 MB files); on Render's
# free plan we skip it, so the cloud Bot API's 20 MB limit applies until it is added back.
FROM python:3.11-slim

RUN apt-get update && apt-get install -y --no-install-recommends \
        ffmpeg libpango-1.0-0 libpangoft2-1.0-0 libcairo2 libgdk-pixbuf-2.0-0 \
        libharfbuzz-subset0 fonts-noto-core libssl3 zlib1g \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .

ENV DATA_DIR=/data PYTHONUNBUFFERED=1 PORT=8080
EXPOSE 8080
CMD ["sh", "deploy/start.sh"]
