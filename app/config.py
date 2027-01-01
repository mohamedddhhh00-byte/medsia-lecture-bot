# -*- coding: utf-8 -*-
"""Everything comes from the environment. Nothing secret lives in the code."""
import os


def _int(name, default):
    try:
        return int(os.environ.get(name, default))
    except (TypeError, ValueError):
        return default


class Config:
    def __init__(self):
        self.token = os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()
        self.groq_key = os.environ.get("GROQ_API_KEY", "").strip()
        # One key per project on the free tier, each with its own daily quota (20 requests a
        # day measured). GEMINI_API_KEYS takes a comma-separated list and the engine rotates
        # through them when one runs out; GEMINI_API_KEY alone still works.
        listed = [k.strip() for k in os.environ.get("GEMINI_API_KEYS", "").split(",") if k.strip()]
        single = os.environ.get("GEMINI_API_KEY", "").strip()
        if single and single not in listed:
            listed.append(single)
        self.gemini_keys = listed
        self.gemini_key = self.gemini_keys[0] if self.gemini_keys else ""
        self.gemini_model = os.environ.get("GEMINI_MODEL", "gemini-3-flash-preview")
        self.data_dir = os.environ.get("DATA_DIR", "./data")
        self.db_path = os.path.join(self.data_dir, "medsia.sqlite3")
        self.daily_jobs = _int("DAILY_JOB_LIMIT", 3)
        self.daily_minutes = _int("DAILY_MINUTES_LIMIT", 90)
        self.max_minutes = _int("MAX_RECORDING_MINUTES", 175)   # 2 h 55 m
        self.max_download_mb = _int("MAX_DOWNLOAD_MB", 300)
        # the cloud Bot API stops a bot at 20 MB; a local Bot API server has no such limit
        self.telegram_api = os.environ.get("TELEGRAM_API_BASE", "https://api.telegram.org").rstrip("/")
        self.telegram_files = os.environ.get(
            "TELEGRAM_FILES_BASE", self.telegram_api + "/file").rstrip("/")
        self.note_engine = os.environ.get("NOTE_ENGINE", "llm").strip().lower()
        self.transcribe_model = os.environ.get("GROQ_WHISPER_MODEL", "whisper-large-v3")
        self.chat_model = os.environ.get("GROQ_CHAT_MODEL", "openai/gpt-oss-120b")
        self.groq_base = os.environ.get("GROQ_BASE", "https://api.groq.com/openai/v1").rstrip("/")
        self.chunk_seconds = _int("TRANSCRIBE_CHUNK_SECONDS", 600)
        # a pause between note chunks keeps us under the free 10-requests-a-minute
        self.note_pause = _int("NOTE_PAUSE_SECONDS", 30)
        self.restore_terms = os.environ.get("RESTORE_LATIN_TERMS", "on").strip().lower() \
            not in ("0", "off", "no", "false")
        self.retention_hours = _int("RETENTION_HOURS", 2)
        self.brand = os.environ.get("BRAND", "Medsia")
        self.work_dir = os.path.join(self.data_dir, "work")
        # the local Bot API server keeps its own copy of every file it hands us
        self.botapi_dir = os.environ.get("BOTAPI_DIR", os.path.join(self.data_dir, "botapi"))
        # the college books the site already has (pictures for "صور على محاضرة")
        self.supabase_url = os.environ.get("SUPABASE_URL", "").rstrip("/")
        self.supabase_key = os.environ.get("SUPABASE_SERVICE_KEY", "").strip()
        self.book_cache = os.environ.get("BOOK_CACHE_DIR", os.path.join(self.data_dir, "books"))
        self.font_regular = os.environ.get(
            "FONT_REGULAR", os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                                         "assets", "NotoNaskhArabic-Regular.ttf"))
        self.font_sans = os.environ.get(
            "FONT_SANS", os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                                      "assets", "DejaVuSans.ttf"))
        self.font_sans_bold = os.environ.get(
            "FONT_SANS_BOLD", os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                                           "assets", "DejaVuSans-Bold.ttf"))
        assets = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "assets")
        self.font_inter = os.environ.get("FONT_INTER", os.path.join(assets, "Inter.woff2"))
        self.font_serif = os.environ.get("FONT_SERIF", os.path.join(assets, "SourceSerif4.woff2"))
        self.font_naskh = os.environ.get("FONT_NASKH", os.path.join(assets, "NotoNaskhArabic.woff2"))
        self.font_naskh_bold = os.environ.get("FONT_NASKH_BOLD",
                                             os.path.join(assets, "NotoNaskhArabic-Bold.ttf"))
        self.logo = os.environ.get("LOGO", os.path.join(assets, "medsia-logo.png"))
        self.font_bold = os.environ.get(
            "FONT_BOLD", os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                                      "assets", "NotoNaskhArabic-Bold.ttf"))

    def check(self):
        problems = []
        if not self.token:
            problems.append("TELEGRAM_BOT_TOKEN is empty")
        if not self.groq_key:
            problems.append("GROQ_API_KEY is empty")
        return problems
