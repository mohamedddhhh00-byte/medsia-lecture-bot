# -*- coding: utf-8 -*-
"""Gemini as the writing and transcription engine, behind the same two calls the bot uses."""
import json, os, time, urllib.request

BASE = "https://generativelanguage.googleapis.com/v1beta"


class GeminiError(Exception):
    def __init__(self, message, status=None):
        Exception.__init__(self, message)
        self.status = status


class Gemini:
    def __init__(self, api_key, model="gemini-3-flash-preview", fallback="gemini-flash-latest"):
        self.key = api_key
        self.model = model
        self.fallback = fallback

    def _post(self, url, body, timeout=300):
        req = urllib.request.Request(url, data=json.dumps(body).encode(), method="POST",
                                     headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.loads(r.read().decode())

    def chat_json(self, system, user, attempts=3, max_tokens=8000):
        body = {"systemInstruction": {"parts": [{"text": system}]},
                "contents": [{"parts": [{"text": user}]}],
                "generationConfig": {"temperature": 0.1, "maxOutputTokens": max_tokens,
                                     "responseMimeType": "application/json"}}
        last = None
        for model in (self.model, self.fallback):
            for attempt in range(attempts):
                try:
                    d = self._post("%s/models/%s:generateContent?key=%s" % (BASE, model, self.key), body)
                    parts = d["candidates"][0]["content"]["parts"]
                    return "".join(p.get("text", "") for p in parts)
                except urllib.error.HTTPError as e:
                    text = e.read().decode("utf-8", "replace")
                    last = GeminiError("gemini %s %s" % (e.code, text[:200]), status=e.code)
                    if e.code in (429, 503):
                        time.sleep(6 * (attempt + 1)); continue
                    break
                except Exception as e:                                    # noqa: BLE001
                    last = GeminiError("gemini: %s" % e)
                    time.sleep(3)
        raise last

    def transcribe(self, path, workdir=None, on_progress=None, prompt=None):
        data = open(path, "rb").read()
        req = urllib.request.Request(
            "%s/../upload/v1beta/files?key=%s" % (BASE, self.key), data=data, method="POST",
            headers={"X-Goog-Upload-Protocol": "raw", "X-Goog-Upload-Command": "upload, finalize",
                     "Content-Type": "audio/m4a"})
        with urllib.request.urlopen(req, timeout=600) as r:
            uri = json.loads(r.read().decode())["file"]["uri"]
        if on_progress:
            on_progress(1, 1)
        body = {"contents": [{"parts": [
            {"text": prompt or "فرّغ التسجيل حرفيًا كما هو، والمصطلحات الطبية بالإنجليزي. لا تلخص ولا تحذف."},
            {"file_data": {"mime_type": "audio/m4a", "file_uri": uri}}]}],
            "generationConfig": {"temperature": 0, "maxOutputTokens": 65536}}
        d = self._post("%s/models/%s:generateContent?key=%s" % (BASE, self.model, self.key), body, timeout=900)
        return "".join(p.get("text", "") for p in d["candidates"][0]["content"]["parts"]).strip()
