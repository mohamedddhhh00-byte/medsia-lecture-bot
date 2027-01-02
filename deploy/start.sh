#!/bin/sh
# One container, two processes: the local Bot API server (when api_id/api_hash are set) and the
# bot. The server listens on loopback only, so nothing but the bot can reach it.
set -e

if [ -n "$TELEGRAM_API_ID" ] && [ -n "$TELEGRAM_API_HASH" ]; then
    dir="${DATA_DIR:-/data}/botapi"
    mkdir -p "$dir"
    telegram-bot-api --local \
        --api-id="$TELEGRAM_API_ID" --api-hash="$TELEGRAM_API_HASH" \
        --http-address=127.0.0.1 --http-port=8081 --dir="$dir" &
    export TELEGRAM_API_BASE="http://127.0.0.1:8081"
    export TELEGRAM_FILES_BASE="http://127.0.0.1:8081/file"
    export MAX_DOWNLOAD_MB="${MAX_DOWNLOAD_MB:-300}"
    # give it a moment to open the port; the bot retries anyway
    sleep 2
    echo "local Bot API server up on 127.0.0.1:8081"
else
    echo "no api_id/api_hash: using the cloud Bot API"
    # The docs say 20 MB, but Telegram served a 28,649,814-byte recording to this bot
    # (getFile + download, 200, exact byte count), so the cap below is the real one.
    export MAX_DOWNLOAD_MB="${MAX_DOWNLOAD_MB:-300}"
fi

exec python bot.py
