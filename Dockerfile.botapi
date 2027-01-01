# ---- the local Bot API server -------------------------------------------------
# The cloud Bot API stops a bot at 20 MB per file; this server lifts that cap, which is
# what a 300 MB lecture recording needs. Built from Telegram's own source.
FROM debian:bookworm-slim AS botapi

RUN apt-get update && apt-get install -y --no-install-recommends \
        git cmake g++ make libssl-dev zlib1g-dev ca-certificates \
    && rm -rf /var/lib/apt/lists/*

RUN git clone --depth 1 https://github.com/tdlib/telegram-bot-api.git /src
WORKDIR /src/build
RUN cmake -DCMAKE_BUILD_TYPE=Release -DCMAKE_INSTALL_PREFIX:PATH=/usr/local .. \
    && cmake --build . --target install -j"$(nproc)"

# ---- the bot ------------------------------------------------------------------
FROM python:3.11-slim

# ffmpeg splits long recordings; the pango/cairo stack is what WeasyPrint draws with;
# fonts-noto-core is the fallback for anything the bundled font lacks.
RUN apt-get update && apt-get install -y --no-install-recommends \
        ffmpeg libpango-1.0-0 libpangoft2-1.0-0 libcairo2 libgdk-pixbuf-2.0-0 \
        libharfbuzz-subset0 fonts-noto-core libssl3 zlib1g \
    && rm -rf /var/lib/apt/lists/*

COPY --from=botapi /usr/local/bin/telegram-bot-api /usr/local/bin/telegram-bot-api

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .

ENV DATA_DIR=/data PYTHONUNBUFFERED=1 PORT=8080
EXPOSE 8080
VOLUME ["/data"]
CMD ["sh", "deploy/start.sh"]
