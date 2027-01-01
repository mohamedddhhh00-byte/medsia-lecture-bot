# -*- coding: utf-8 -*-
"""Webhook mode: Telegram pushes each update to us, so a host that sleeps on idle
(Render's free plan) wakes on the message instead of needing a poller."""
import json
import logging
import os
import queue
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

log = logging.getLogger(__name__)


class _Handler(BaseHTTPRequestHandler):
    bot = None
    secret = ""
    work = None

    def log_message(self, *args):          # keep the log clean
        pass

    def _send(self, code, body=b"ok"):
        self.send_response(code)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path.startswith("/health") or self.path == "/":
            return self._send(200, b"ok")
        return self._send(404, b"not found")

    def do_POST(self):
        path = self.path.split("?")[0].rstrip("/")
        want = "/telegram" + (("/" + self.secret) if self.secret else "")
        if path != want:
            return self._send(404, b"not found")
        try:
            length = int(self.headers.get("Content-Length") or 0)
            update = json.loads(self.rfile.read(length).decode("utf-8"))
        except Exception:                                    # noqa: BLE001
            return self._send(400, b"bad update")
        self.work.put(update)
        return self._send(200, b"ok")


def _worker(bot, work):
    while True:
        update = work.get()
        try:
            bot.handle(update)
        except Exception:                                    # noqa: BLE001
            log.exception("failed to handle an update")
        finally:
            work.task_done()


def serve(bot, port=None, secret=None):
    """Start the webhook door and return the server (or None when no port)."""
    port = int(port or os.environ.get("PORT") or 0)
    if not port:
        return None
    work = queue.Queue()
    _Handler.bot = bot
    _Handler.secret = secret or ""
    _Handler.work = work
    threading.Thread(target=_worker, args=(bot, work), daemon=True).start()
    server = ThreadingHTTPServer(("0.0.0.0", port), _Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server


def public_url():
    return (os.environ.get("WEBHOOK_URL")
            or os.environ.get("RENDER_EXTERNAL_URL")
            or "").rstrip("/")


def register(bot, url, secret=None):
    """Tell Telegram where to push. Safe to call on every boot."""
    if not url:
        return None
    target = url + "/telegram" + (("/" + secret) if secret else "")
    params = {"url": target, "drop_pending_updates": False,
              "allowed_updates": ["message", "callback_query"]}
    if secret:
        params["secret_token"] = secret
    return bot.tg._call("setWebhook", params)
