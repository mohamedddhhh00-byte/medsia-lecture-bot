# -*- coding: utf-8 -*-
"""Telegram Bot API over plain urllib: no dependencies, no framework."""
import json
import os
import time
import urllib.error
import urllib.request
import uuid

API = "https://api.telegram.org"
FILES = "https://api.telegram.org/file"


class TelegramError(Exception):
    def __init__(self, message, code=None):
        super().__init__(message)
        self.code = code


def _request(url, data=None, headers=None, method="POST", timeout=60):
    req = urllib.request.Request(url, data=data, headers=headers or {}, method=method)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.read()
    except urllib.error.HTTPError as e:
        raise TelegramError("%s %s" % (e.code, e.read()[:300]), code=e.code)
    except urllib.error.URLError as e:
        raise TelegramError(str(e.reason))


class Bot:
    def __init__(self, token, api=API, files=FILES):
        self.token = token
        self.api = api.rstrip("/")
        self.files = files.rstrip("/")
        self._me = None

    def _call(self, method, params=None, files=None, timeout=60):
        url = "%s/bot%s/%s" % (self.api, self.token, method)
        for attempt in range(3):
            try:
                if files:
                    body, ctype = _multipart(params or {}, files)
                    raw = _request(url, body, {"Content-Type": ctype}, timeout=timeout)
                else:
                    raw = _request(url, json.dumps(params or {}).encode(),
                                   {"Content-Type": "application/json"}, timeout=timeout)
                out = json.loads(raw.decode())
                if not out.get("ok"):
                    raise TelegramError(out.get("description", "error"), code=out.get("error_code"))
                return out["result"]
            except TelegramError as exc:
                if exc.code == 429 and attempt < 2:
                    time.sleep(3)
                    continue
                raise

    # -- reading --------------------------------------------------------
    def updates(self, offset=None, timeout=25):
        params = {"timeout": timeout}
        if offset is not None:
            params["offset"] = offset
        return self._call("getUpdates", params, timeout=timeout + 15)

    def get_me(self):
        if self._me is None:
            self._me = self._call("getMe", {})
        return self._me

    def answer_callback(self, callback_id, text=None):
        params = {"callback_query_id": callback_id}
        if text:
            params["text"] = text
        try:
            return self._call("answerCallbackQuery", params)
        except TelegramError:
            return None

    def get_file(self, file_id):
        return self._call("getFile", {"file_id": file_id})["file_path"]

    def download(self, file_path, dest, max_bytes=None):
        url = "%s/bot%s/%s" % (self.files, self.token, file_path)
        written = 0
        with urllib.request.urlopen(url, timeout=600) as r, open(dest, "wb") as f:
            while True:
                chunk = r.read(256 * 1024)
                if not chunk:
                    break
                written += len(chunk)
                if max_bytes and written > max_bytes:
                    raise TelegramError("file too large", code=413)
                f.write(chunk)
        return written

    # -- writing --------------------------------------------------------
    def send(self, chat_id, text, reply_to=None, markup=None):
        params = {"chat_id": chat_id, "text": text, "disable_web_page_preview": True}
        if reply_to:
            params["reply_to_message_id"] = reply_to
            params["allow_sending_without_reply"] = True
        if markup:
            params["reply_markup"] = markup
        return self._call("sendMessage", params)

    def edit(self, chat_id, message_id, text, markup=None):
        params = {"chat_id": chat_id, "message_id": message_id, "text": text}
        if markup is not None:
            params["reply_markup"] = markup
        try:
            return self._call("editMessageText", params)
        except TelegramError:
            return None

    def delete(self, chat_id, message_id):
        try:
            return self._call("deleteMessage", {"chat_id": chat_id, "message_id": message_id})
        except TelegramError:
            return None

    def send_document(self, chat_id, path, caption=None, reply_to=None):
        params = {"chat_id": chat_id}
        if caption:
            params["caption"] = caption[:1024]
        if reply_to:
            params["reply_to_message_id"] = reply_to
        return self._call("sendDocument", params, files={"document": path}, timeout=600)

    def typing(self, chat_id, action="upload_document"):
        try:
            self._call("sendChatAction", {"chat_id": chat_id, "action": action})
        except TelegramError:
            pass


def _multipart(fields, files):
    boundary = "----medsia" + uuid.uuid4().hex
    out = []
    for k, v in fields.items():
        out.append(("--%s\r\n" % boundary).encode())
        out.append(('Content-Disposition: form-data; name="%s"\r\n\r\n' % k).encode())
        out.append(str(v).encode() + b"\r\n")
    for k, path in files.items():
        out.append(("--%s\r\n" % boundary).encode())
        out.append(('Content-Disposition: form-data; name="%s"; filename="%s"\r\n'
                    % (k, os.path.basename(path))).encode())
        out.append(b"Content-Type: application/octet-stream\r\n\r\n")
        with open(path, "rb") as f:
            out.append(f.read())
        out.append(b"\r\n")
    out.append(("--%s--\r\n" % boundary).encode())
    return b"".join(out), "multipart/form-data; boundary=%s" % boundary
