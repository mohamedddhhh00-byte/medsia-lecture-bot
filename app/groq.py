# -*- coding: utf-8 -*-
"""Groq: whisper for the audio, a chat model for the note.

Long recordings are cut into pieces with ffmpeg and transcribed one by one, because
every provider caps the upload size and the free plan caps requests per minute.
"""
import json
import os
import shutil
import subprocess
import time
import urllib.error
import urllib.request
import uuid


class GroqError(Exception):
    def __init__(self, message, status=None, retry_after=None):
        super().__init__(message)
        self.status = status
        self.retry_after = retry_after


def ffmpeg_bin():
    for c in (os.environ.get("FFMPEG", ""), "ffmpeg", "/usr/bin/ffmpeg",
              "/opt/instinct/media/bin/ffmpeg"):
        if c and shutil.which(c):
            return c
    return None


def duration_of(path):
    exe = ffmpeg_bin()
    probe = shutil.which("ffprobe") or (os.path.dirname(exe) + "/ffprobe" if exe else None)
    if not probe or not os.path.exists(path):
        return None
    try:
        out = subprocess.run([probe, "-v", "error", "-show_entries", "format=duration",
                              "-of", "json", path], capture_output=True, text=True, timeout=60)
        return float(json.loads(out.stdout)["format"]["duration"])
    except Exception:                                  # noqa: BLE001
        return None


def split_audio(path, workdir, chunk_seconds=600):
    """Cut the recording into pieces small enough to upload, in order."""
    exe = ffmpeg_bin()
    if not exe:
        return [path]
    total = duration_of(path)
    if total and total <= chunk_seconds:
        return [path]
    pattern = os.path.join(workdir, "part-%03d.m4a")
    proc = subprocess.run(
        [exe, "-y", "-i", path, "-vn", "-ac", "1", "-ar", "16000", "-c:a", "aac",
         "-b:a", "48k", "-f", "segment", "-segment_time", str(chunk_seconds),
         "-reset_timestamps", "1", pattern],
        capture_output=True, text=True, timeout=3600)
    parts = sorted(p for p in os.listdir(workdir) if p.startswith("part-") and p.endswith(".m4a"))
    if not parts:
        raise GroqError("ffmpeg could not split the audio: %s" % (proc.stderr or "")[-300:])
    return [os.path.join(workdir, p) for p in parts]


class Groq:
    def __init__(self, api_key, base="https://api.groq.com/openai/v1",
                 whisper_model="whisper-large-v3", chat_model="openai/gpt-oss-120b", log=None):
        self.key = api_key
        self.base = base.rstrip("/")
        self.whisper_model = whisper_model
        self.chat_model = chat_model
        self.log = log or (lambda *a, **k: None)

    # -- audio ----------------------------------------------------------
    def transcribe_file(self, path, language="ar", attempts=3):
        boundary = "----groq" + uuid.uuid4().hex
        parts = []
        for k, v in (("model", self.whisper_model), ("language", language),
                     ("response_format", "json"), ("temperature", "0")):
            parts.append(("--%s\r\n" % boundary).encode())
            parts.append(('Content-Disposition: form-data; name="%s"\r\n\r\n' % k).encode())
            parts.append(str(v).encode() + b"\r\n")
        parts.append(("--%s\r\n" % boundary).encode())
        parts.append(('Content-Disposition: form-data; name="file"; filename="%s"\r\n'
                      % os.path.basename(path)).encode())
        parts.append(b"Content-Type: audio/m4a\r\n\r\n")
        with open(path, "rb") as f:
            parts.append(f.read())
        parts.append(b"\r\n")
        parts.append(("--%s--\r\n" % boundary).encode())
        body = b"".join(parts)

        for attempt in range(attempts):
            req = urllib.request.Request(
                self.base + "/audio/transcriptions", data=body, method="POST",
                headers={"Authorization": "Bearer " + self.key,
                         "User-Agent": "medsia-bot/1.0",
                         "Accept": "application/json",
                         "Content-Type": "multipart/form-data; boundary=%s" % boundary})
            try:
                with urllib.request.urlopen(req, timeout=1800) as r:
                    return json.loads(r.read().decode()).get("text", "").strip()
            except urllib.error.HTTPError as e:
                text = e.read().decode("utf-8", "replace")
                if e.code == 429 and attempt < attempts - 1:
                    time.sleep(8 * (attempt + 1))
                    continue
                raise GroqError("transcription failed: %s %s" % (e.code, text[:300]), status=e.code)
            except urllib.error.URLError as e:
                raise GroqError("network: %s" % e.reason)
        raise GroqError("transcription failed after retries")

    def transcribe(self, path, workdir, chunk_seconds=600, on_progress=None):
        """Whole recording -> one text. Progress is reported per piece."""
        parts = split_audio(path, workdir, chunk_seconds)
        texts = []
        for i, part in enumerate(parts, start=1):
            if on_progress:
                on_progress(i, len(parts))
            texts.append(self.transcribe_file(part))
            if i < len(parts):
                time.sleep(2)          # be kind to the free plan's requests per minute
        return " ".join(t for t in texts if t).strip()

    # -- chat -----------------------------------------------------------
    def chat_json(self, system, user, attempts=3, max_tokens=1500):
        payload = json.dumps({
            "model": self.chat_model, "temperature": 0.1, "max_tokens": max_tokens,
            "response_format": {"type": "json_object"},
            **({"reasoning_effort": "low"} if "gpt-oss" in self.chat_model else {}),
            "messages": [{"role": "system", "content": system},
                         {"role": "user", "content": user}],
        }).encode()
        for attempt in range(attempts):
            req = urllib.request.Request(
                self.base + "/chat/completions", data=payload, method="POST",
                headers={"Authorization": "Bearer " + self.key,
                         "User-Agent": "medsia-bot/1.0",
                "Content-Type": "application/json"})
            try:
                with urllib.request.urlopen(req, timeout=180) as r:
                    data = json.loads(r.read().decode())
                return data["choices"][0]["message"]["content"]
            except urllib.error.HTTPError as e:
                text = e.read().decode("utf-8", "replace")
                if e.code == 429 and attempt < attempts - 1:
                    time.sleep(10 * (attempt + 1))
                    continue
                raise GroqError("chat failed: %s %s" % (e.code, text[:300]), status=e.code)
            except urllib.error.URLError as e:
                raise GroqError("network: %s" % e.reason)
        raise GroqError("chat failed after retries")
