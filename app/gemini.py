# -*- coding: utf-8 -*-
"""Gemini as the writing and transcription engine, behind the same two calls the bot uses."""
import json, os, time, urllib.request

BASE = "https://generativelanguage.googleapis.com/v1beta"


class GeminiError(Exception):
    def __init__(self, message, status=None):
        Exception.__init__(self, message)
        self.status = status


class Gemini:
    """Gemini with one or more keys. When a key's quota is gone (429) the next key takes over.

    Each Google project has its own free daily quota, so a list of keys is a list of quotas.
    A key that came back 429 is remembered and skipped for the rest of the run instead of
    costing another request every call.
    """

    def __init__(self, api_key, model="gemini-3-flash-preview", fallback="gemini-flash-latest"):
        keys = api_key if isinstance(api_key, (list, tuple)) else [api_key]
        self.keys = [k.strip() for k in keys if k and k.strip()]
        self.spent = set()
        self.key = self.keys[0] if self.keys else ""
        self.model = model
        self.fallback = fallback

    def _rotate(self):
        """Move to the next key that has not answered 429 yet. False when none is left."""
        for key in self.keys:
            if key in self.spent or key == self.key:
                continue
            self.key = key
            return True
        return False

    @property
    def key_count(self):
        return len(self.keys)

    def _post(self, url, body, timeout=300):
        req = urllib.request.Request(url, data=json.dumps(body).encode(), method="POST",
                                     headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.loads(r.read().decode())

    def chat_json(self, system, user, attempts=3, max_tokens=8000):
        # Gemini 3 spends maxOutputTokens on thinking before it writes a word, and a long note
        # then comes back cut in half. Thinking is switched off for this kind of structured
        # answer, and the ceiling is the model's own maximum so a big note fits.
        body = {"systemInstruction": {"parts": [{"text": system}]},
                "contents": [{"parts": [{"text": user}]}],
                "generationConfig": {"temperature": 0.1, "maxOutputTokens": max(max_tokens, 65536),
                                     "responseMimeType": "application/json",
                                     "thinkingConfig": {"thinkingBudget": 0}}}
        return self._ask(body, attempts)

    def _ask(self, body, attempts=3):
        """Ask once; an answer with no text is asked again with the thinking budget switched off.

        Gemini 3 thinks before it answers, and the thinking is billed against maxOutputTokens:
        on a long note the budget runs out before the first word and the candidate comes back
        with no parts at all. The second ask is the same request with thinking turned off.
        """
        last = None
        for model in (self.model, self.fallback):
            for attempt in range(attempts):
                try:
                    d = self._post("%s/models/%s:generateContent?key=%s" % (BASE, model, self.key), body)
                    candidate = (d.get("candidates") or [{}])[0]
                    parts = (candidate.get("content") or {}).get("parts") or []
                    text = "".join(p.get("text", "") for p in parts)
                    if text.strip():
                        return text
                    reason = candidate.get("finishReason")
                    last = GeminiError("gemini empty answer (%s)" % reason)
                    quiet = json.loads(json.dumps(body))
                    quiet.setdefault("generationConfig", {})["thinkingConfig"] = {"thinkingBudget": 0}
                    try:
                        d = self._post("%s/models/%s:generateContent?key=%s" % (BASE, model, self.key), quiet)
                        candidate = (d.get("candidates") or [{}])[0]
                        parts = (candidate.get("content") or {}).get("parts") or []
                        text = "".join(p.get("text", "") for p in parts)
                        if text.strip():
                            return text
                    except urllib.error.HTTPError:
                        pass
                    continue
                except urllib.error.HTTPError as e:
                    text = e.read().decode("utf-8", "replace")
                    last = GeminiError("gemini %s %s" % (e.code, text[:200]), status=e.code)
                    if e.code == 429:
                        self.spent.add(self.key)
                        if self._rotate():
                            continue          # another project's quota, no waiting needed
                        time.sleep(6 * (attempt + 1)); continue
                    if e.code == 503:
                        time.sleep(6 * (attempt + 1)); continue
                    break
                except Exception as e:                                    # noqa: BLE001
                    last = GeminiError("gemini: %s" % e)
                    time.sleep(3)
        raise last

    def transcribe(self, path, workdir=None, on_progress=None, prompt=None, attempts=2):
        last = None
        for attempt in range(attempts + self.key_count):
            try:
                return self._transcribe_once(path, on_progress, prompt)
            except Exception as exc:                              # noqa: BLE001
                last = exc
                if getattr(exc, "status", None) == 429:
                    self.spent.add(self.key)
                    if self._rotate():
                        continue                  # the next project still has quota today
                time.sleep(4 * (attempt + 1))     # a broken pipe here is usually the network
        raise GeminiError("gemini transcription failed after %d tries: %s" % (attempts, last))

    def _transcribe_once(self, path, on_progress=None, prompt=None):
        # Resumable upload: Google's documented path for large audio. A single raw POST
        # dies with "EOF occurred in violation of protocol" on anything of real size.
        data = open(path, "rb").read()
        mime = "audio/m4a" if path.lower().endswith((".m4a", ".mp4")) else "audio/ogg"
        if path.lower().endswith((".ogg", ".oga", ".opus")):
            mime = "audio/ogg"
        start_req = urllib.request.Request(
            "https://generativelanguage.googleapis.com/upload/v1beta/files?key=%s" % self.key,
            data=b"", method="POST",
            headers={"X-Goog-Upload-Protocol": "resumable",
                     "X-Goog-Upload-Command": "start",
                     "X-Goog-Upload-Header-Content-Length": str(len(data)),
                     "X-Goog-Upload-Header-Content-Type": mime,
                     "Content-Type": "application/json"})
        with urllib.request.urlopen(start_req, timeout=120) as r:
            session = r.headers.get("X-Goog-Upload-URL")
        if not session:
            raise GeminiError("no upload session from Google")
        up = urllib.request.Request(
            session, data=data, method="POST",
            headers={"X-Goog-Upload-Command": "upload, finalize",
                     "X-Goog-Upload-Offset": "0",
                     "Content-Length": str(len(data))})
        with urllib.request.urlopen(up, timeout=420) as r:
            info = json.loads(r.read().decode())
        uri = info["file"]["uri"]
        if on_progress:
            on_progress(1, 1)
        body = {"contents": [{"parts": [
            {"text": prompt or "فرّغ التسجيل حرفيًا كما هو، والمصطلحات الطبية بالإنجليزي. لا تلخص ولا تحذف."},
            {"file_data": {"mime_type": "audio/m4a", "file_uri": uri}}]}],
            "generationConfig": {"temperature": 0, "maxOutputTokens": 65536}}
        d = self._post("%s/models/%s:generateContent?key=%s" % (BASE, self.model, self.key), body, timeout=600)
        return "".join(p.get("text", "") for p in d["candidates"][0]["content"]["parts"]).strip()
