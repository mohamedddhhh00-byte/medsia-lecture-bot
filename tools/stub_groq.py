# -*- coding: utf-8 -*-
"""A stand-in for Groq, for testing the bot end to end without spending a call.

    python tools/stub_groq.py TRANSCRIPT.txt 9099

It answers the two calls the bot makes, in the same shape Groq does:
  POST /v1/audio/transcriptions  -> {"text": the transcript file}
  POST /v1/chat/completions      -> a note (or questions) whose quotes are real sentences

This is a test double. It is not used by the bot and never ships with it.
"""
import json
import os
import re
import sys
from http.server import BaseHTTPRequestHandler, HTTPServer

TRANSCRIPT = ""
SENTENCES = []


def sentences(text):
    return [s.strip() for s in re.split(r"(?<=[.!?؟])\s+", text) if len(s.split()) > 4]


def note_json():
    """A small note: the quotes are real sentences of the lecture, so the checker keeps them."""
    out = []
    picks = SENTENCES[:8]
    for n, line in enumerate(picks):
        out.append({"chapter": "Lecture" if n < 4 else "Second half",
                    "topic": "Part %d" % (n // 2 + 1),
                    "kind": "important" if n == 3 else "bullet",
                    "text": "Point %d from the lecture." % (n + 1),
                    "quote": line})
    if len(SENTENCES) >= 10:
        out.append({"chapter": "Lecture", "topic": "Comparison", "kind": "table",
                    "head": ["A", "B"],
                    "rows": [{"cells": ["First", "one"], "quote": SENTENCES[0]},
                             {"cells": ["Second", "two"], "quote": SENTENCES[1]}]})
    return {"blocks": out}


def questions_json():
    out = []
    for n, line in enumerate(SENTENCES[:4]):
        out.append({"question": "Question %d?" % (n + 1),
                    "answer": "Answer %d, in her words." % (n + 1), "quote": line})
    return {"questions": out}


class Handler(BaseHTTPRequestHandler):
    def _send(self, payload):
        body = json.dumps(payload, ensure_ascii=False).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_POST(self):                                   # noqa: N802
        length = int(self.headers.get("Content-Length") or 0)
        raw = self.rfile.read(length)
        if self.path.endswith("/audio/transcriptions"):
            return self._send({"text": TRANSCRIPT})
        if self.path.endswith("/chat/completions"):
            try:
                asked = json.loads(raw.decode("utf-8", "replace"))
            except ValueError:
                asked = {}
            text = json.dumps(asked, ensure_ascii=False)
            payload = questions_json() if "questions" in text else note_json()
            return self._send({"choices": [{"message": {"content": json.dumps(payload,
                                                                             ensure_ascii=False)}}]})
        self._send({"error": "unknown path"})

    def log_message(self, *args):
        pass


if __name__ == "__main__":
    path = sys.argv[1]
    port = int(sys.argv[2]) if len(sys.argv) > 2 else 9099
    TRANSCRIPT = open(path, encoding="utf-8").read()
    SENTENCES = sentences(TRANSCRIPT)
    print("stub groq on :%d, %d sentences" % (port, len(SENTENCES)), flush=True)
    HTTPServer(("127.0.0.1", port), Handler).serve_forever()
