# -*- coding: utf-8 -*-
"""A tiny door for the host to knock on.

Free hosts stop a container that looks idle, and their health checks want an answer on a port.
This answers `GET /health` with a plain 200 and a short JSON body, in its own thread, so the
polling loop never waits on it.
"""
import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


class _Handler(BaseHTTPRequestHandler):
    status = {}

    def do_GET(self):                                       # noqa: N802
        if self.path.split("?")[0] not in ("/", "/health", "/healthz"):
            self.send_response(404)
            self.end_headers()
            return
        body = json.dumps(self.status or {"status": "ok"}).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args):                           # the host's probes are not news
        return


def serve(port=None, status=None):
    """Start the door on $PORT (or the port given) and return the server, or None.

    No port and no $PORT means no door: a machine that does not ask for one gets none.
    """
    import os
    if port is None:
        port = int(os.environ.get("PORT") or 0)
        if not port:
            return None
    _Handler.status = status if status is not None else {}
    server = ThreadingHTTPServer(("0.0.0.0", port), _Handler)
    thread = threading.Thread(target=server.serve_forever, name="health", daemon=True)
    thread.start()
    return server
