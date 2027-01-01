# -*- coding: utf-8 -*-
"""A daily counter per student, and nothing else.

No names, no message contents, no transcripts, no audio paths: a Telegram id and a
number that resets every day. That is all a daily cap needs.
"""
import os
import sqlite3
import time

SCHEMA = """
CREATE TABLE IF NOT EXISTS usage (
  user_id  INTEGER NOT NULL,
  day      TEXT NOT NULL,
  jobs     INTEGER NOT NULL DEFAULT 0,
  seconds  INTEGER NOT NULL DEFAULT 0,
  PRIMARY KEY (user_id, day)
);
CREATE TABLE IF NOT EXISTS settings (
  user_id  INTEGER PRIMARY KEY,
  lang     TEXT    NOT NULL DEFAULT 'en',
  images   INTEGER NOT NULL DEFAULT 1
);
"""


def today():
    return time.strftime("%Y-%m-%d")


class Store:
    def __init__(self, path):
        self.path = path
        os.makedirs(os.path.dirname(os.path.abspath(path)) or ".", exist_ok=True)
        with self._conn() as c:
            c.executescript(SCHEMA)

    def _conn(self):
        conn = sqlite3.connect(self.path, timeout=30, isolation_level=None)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA journal_mode=WAL")
        conn.execute("PRAGMA secure_delete=ON")
        return conn

    def usage_today(self, user_id):
        row = self._conn().execute(
            "SELECT jobs, seconds FROM usage WHERE user_id=? AND day=?",
            (int(user_id), today())).fetchone()
        return dict(row) if row else {"jobs": 0, "seconds": 0}

    def settings(self, user_id):
        row = self._conn().execute(
            "SELECT lang, images FROM settings WHERE user_id=?", (int(user_id),)).fetchone()
        if not row:
            return {"lang": "en", "images": 1}
        return {"lang": row["lang"], "images": int(row["images"])}

    def set_lang(self, user_id, lang):
        self._conn().execute(
            "INSERT INTO settings (user_id, lang) VALUES (?,?) "
            "ON CONFLICT(user_id) DO UPDATE SET lang=excluded.lang", (int(user_id), lang))

    def set_images(self, user_id, on):
        self._conn().execute(
            "INSERT INTO settings (user_id, images) VALUES (?,?) "
            "ON CONFLICT(user_id) DO UPDATE SET images=excluded.images",
            (int(user_id), 1 if on else 0))

    def day_total(self):
        row = self._conn().execute(
            "SELECT COALESCE(SUM(jobs),0) AS n FROM usage WHERE day=?", (today(),)).fetchone()
        return int(row["n"])

    def add_usage(self, user_id, seconds):
        self._conn().execute(
            "INSERT INTO usage (user_id, day, jobs, seconds) VALUES (?,?,1,?) "
            "ON CONFLICT(user_id, day) DO UPDATE SET jobs=jobs+1, seconds=seconds+excluded.seconds",
            (int(user_id), today(), int(seconds or 0)))
