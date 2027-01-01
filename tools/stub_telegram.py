# -*- coding: utf-8 -*-
"""A stand-in for the Telegram Bot API, for testing the bot's own HTTP layer offline.

    python tools/stub_telegram.py RECORDING.m4a 8080 /tmp/out

It plays a scripted conversation: a student sends a recording, presses "تفريغ طبي", and the bot
does the rest. Everything the bot sends is written to /tmp/out, including the PDF it uploads.
This is a test double; it never ships with the bot.
"""
import json
import os
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

AUDIO = b""
OUT = "/tmp/stub-tg"
MODE = "medical"
STEPS = []
state = {"step": 0, "sent": [], "docs": 0}


def updates_for(offset):
    """One update per poll: the recording, then the button, then silence."""
    if state["step"] == 0:
        state["step"] = 1
        return [{"update_id": 1, "message": {
            "message_id": 11, "date": 0,
            "chat": {"id": 42, "type": "private"}, "from": {"id": 42, "is_bot": False},
            "voice": {"file_id": "VOICE1", "file_unique_id": "u1", "duration": 2050,
                      "file_size": len(AUDIO), "mime_type": "audio/ogg"}}}]
    if state["step"] == 1:
        state["step"] = 2
        return [{"update_id": 2, "callback_query": {
            "id": "CB1", "from": {"id": 42, "is_bot": False}, "chat_instance": "ci",
            "data": "mode:" + MODE,
            "message": {"message_id": 12, "date": 0,
                        "chat": {"id": 42, "type": "private"}, "text": "?"}}}]
    return []


class Handler(BaseHTTPRequestHandler):
    def _json(self, payload, code=200):
        body = json.dumps(payload, ensure_ascii=False).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _ok(self, result=True):
        self._json({"ok": True, "result": result})

    def do_GET(self):                                     # noqa: N802
        if "/file/" in self.path:
            self.send_response(200)
            self.send_header("Content-Type", "audio/mp4")
            self.send_header("Content-Length", str(len(AUDIO)))
            self.end_headers()
            self.wfile.write(AUDIO)
            return
        self._json({"ok": False, "description": "not found"}, 404)

    def do_POST(self):                                    # noqa: N802
        length = int(self.headers.get("Content-Length") or 0)
        raw = self.rfile.read(length)
        method = self.path.rsplit("/", 1)[-1]
        os.makedirs(OUT, exist_ok=True)

        if method == "getMe":
            return self._ok({"id": 7, "is_bot": True, "first_name": "Medsia",
                             "username": "medsia_notes_bot"})
        if method == "getUpdates":
            body = json.loads(raw or b"{}")
            offset = body.get("offset") or 0
            if offset >= 3:
                return self._ok([])
            return self._ok(updates_for(offset))
        if method == "getFile":
            return self._ok({"file_id": "VOICE1", "file_path": "voice/lecture.oga",
                             "file_size": len(AUDIO)})
        if method == "sendDocument":
            state["docs"] += 1
            with open(os.path.join(OUT, "document-%d.bin" % state["docs"]), "wb") as f:
                f.write(raw)
            return self._ok({"message_id": 900 + state["docs"]})
        if method in ("sendMessage", "editMessageText", "sendChatAction",
                      "answerCallbackQuery", "deleteMessage"):
            try:
                body = json.loads(raw or b"{}")
            except ValueError:
                body = {"raw": raw[:200].decode("utf-8", "replace")}
            state["sent"].append({"method": method, "body": body})
            with open(os.path.join(OUT, "calls.jsonl"), "a", encoding="utf-8") as f:
                f.write(json.dumps({"method": method, "body": body}, ensure_ascii=False) + "\n")
            return self._ok({"message_id": 500 + len(state["sent"])})
        self._json({"ok": False, "description": "unknown method " + method}, 404)

    def log_message(self, *args):
        pass


if __name__ == "__main__":
    AUDIO = open(sys.argv[1], "rb").read()
    port = int(sys.argv[2]) if len(sys.argv) > 2 else 8080
    OUT = sys.argv[3] if len(sys.argv) > 3 else "/tmp/stub-tg"
    MODE = sys.argv[4] if len(sys.argv) > 4 else "medical"
    print("stub telegram on :%d, %d bytes of audio, writing to %s" % (port, len(AUDIO), OUT),
          flush=True)
    ThreadingHTTPServer(("127.0.0.1", port), Handler).serve_forever()
