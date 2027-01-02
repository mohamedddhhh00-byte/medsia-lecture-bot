#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Medsia lecture bot: send a recording, choose what you want, get a PDF back.

    python bot.py

Everything it needs comes from the environment; see .env.example.
"""
import logging
import os
import queue
import shutil
import signal
import sys
import threading
import time
import uuid

from app import doc as docmod, webhook
from app import audio as audiomod, engine as enginemod, figures, library, messages_ar as M, note_en, note_flow
from app.config import Config
from app.groq import Groq, GroqError, duration_of, ffmpeg_bin
from app.limits import Limiter
from app import health
from app.render_doc import images_pdf, note_pdf, questions_pdf, verbatim_pdf
from app.store import Store
from app.terms import apply_terms
from app.telegram import Bot as Telegram, TelegramError

log = logging.getLogger("medsia")
STOP = threading.Event()
AUDIO_MIME = ("audio/", "video/")
AUDIO_EXT = {".m4a", ".mp3", ".ogg", ".oga", ".opus", ".wav", ".aac", ".flac", ".amr",
             ".mp4", ".m4v", ".mov", ".webm"}
DECK_EXT = {".pdf", ".pptx"}
MODES = ("medical", "questions", "verbatim")


class Cancelled(Exception):
    """The student asked us to stop."""


def fmt_duration(seconds):
    if not seconds:
        return "—"
    total = int(round(seconds))
    h, rem = divmod(total, 3600)
    m, s = divmod(rem, 60)
    return "%d:%02d:%02d" % (h, m, s) if h else "%02d:%02d" % (m, s)


def pick_deck(message):
    """The lecture's own slides, if the student sent them."""
    document = message.get("document")
    if not document:
        return None
    name = (document.get("file_name") or "").lower()
    mime = document.get("mime_type") or ""
    if os.path.splitext(name)[1] in DECK_EXT or mime in (
            "application/pdf",
            "application/vnd.openxmlformats-officedocument.presentationml.presentation"):
        return document
    return None


def pick_media(message):
    for key in ("voice", "audio", "video", "video_note", "document"):
        item = message.get(key)
        if not item:
            continue
        mime = item.get("mime_type") or ""
        if key == "document" and mime and not mime.startswith(AUDIO_MIME):
            name = (item.get("file_name") or "").lower()
            if os.path.splitext(name)[1] not in AUDIO_EXT:
                continue
        return item
    return None


class MedsiaBot:
    def __init__(self, config):
        self.config = config
        self.tg = Telegram(config.token, api=config.telegram_api, files=config.telegram_files)
        self.store = Store(config.db_path)
        self.limiter = Limiter(self.store, config)
        # Gemini transcribes and writes; Groq is the fallback. The bot only ever talks
        # to this object, so nothing downstream knows which engine answered.
        self.groq = enginemod.Engine(config, log_=log)
        self.jobs = queue.Queue()
        self.offset_path = os.path.join(config.data_dir, "offset.txt")
        self.pending_dir = os.path.join(config.data_dir, "pending")
        self.awaiting = {}       # user_id -> the recording waiting for a choice
        self.awaiting_images = set()   # users who tapped "صور على محاضرة" and owe a lecture name
        self.running = {}        # user_id -> start time while their job runs
        self.stale_after = 10 * 60   # a job that outlives this is treated as dead
        self.cancelled = set()   # user ids that pressed /cancel
        os.makedirs(config.work_dir, exist_ok=True)

    # -- offset ---------------------------------------------------------
    def _offset(self):
        try:
            return int(open(self.offset_path).read().strip())
        except (OSError, ValueError):
            return None

    def _save_offset(self, value):
        try:
            with open(self.offset_path, "w") as f:
                f.write(str(value))
        except OSError:
            pass

    # -- routing --------------------------------------------------------
    @property
    def pause(self):
        """Seconds to wait between model calls: only the Groq fallback needs one."""
        # Gemini's free tier allows five requests a minute for the whole project, so the
        # note's parts have to be paced; without this the later parts come back 429.
        if getattr(self.groq, "gemini", None) is not None:
            return int(os.environ.get("GEMINI_PAUSE_SECONDS", "15"))
        return self.config.note_pause

    def handle(self, update):
        self.clear_stale_jobs()
        if update.get("callback_query"):
            return self.on_callback(update["callback_query"])
        message = update.get("message") or update.get("edited_message")
        if message:
            self.on_message(message)

    def on_message(self, message):
        chat_id = (message.get("chat") or {}).get("id")
        user_id = (message.get("from") or {}).get("id") or chat_id
        if chat_id is None:
            return
        text = (message.get("text") or "").strip()
        reply_to = message.get("message_id")

        if text.startswith("/"):
            return self.on_command(chat_id, user_id, text.split()[0].split("@")[0].lower(), reply_to)

        if user_id in self.awaiting_images and text:
            self.awaiting_images.discard(user_id)
            return self.send_pictures(chat_id, user_id, text, reply_to)

        deck = pick_deck(message)
        if deck:
            return self.take_deck(chat_id, user_id, deck, message)

        media = pick_media(message)
        if media:
            return self.take_recording(chat_id, user_id, media, message)

        if text == M.MENU_MEDICAL:
            self.tg.send(chat_id, M.SEND_RECORDING, reply_to=reply_to, markup=M.MENU)
            return
        if text == M.MENU_IMAGES:
            self.awaiting_images.add(user_id)
            self.tg.send(chat_id, M.IMAGES_NAME, reply_to=reply_to, markup=M.MENU)
            return
        if text == M.MENU_SHARE:
            return self.share(chat_id, reply_to)
        if text == M.MENU_SETTINGS:
            return self.show_settings(chat_id, user_id, reply_to)
        if text == M.MENU_STATS:
            return self.show_stats(chat_id, user_id, reply_to)

        self.tg.send(chat_id, M.WELCOME.format(n=self.config.daily_jobs,
                                               minutes=self.config.max_minutes),
                     reply_to=reply_to, markup=M.MENU)

    def on_command(self, chat_id, user_id, command, reply_to):
        if command == "/start":
            return self.tg.send(chat_id, M.WELCOME.format(n=self.config.daily_jobs,
                                                          minutes=self.config.max_minutes),
                                reply_to=reply_to, markup=M.MENU)
        if command in ("/help", "/menu"):
            return self.tg.send(chat_id, M.HELP.format(mb=self.config.max_download_mb,
                                                       minutes=self.config.max_minutes),
                                reply_to=reply_to, markup=M.MENU)
        if command == "/lang":
            return self.show_settings(chat_id, user_id, reply_to)
        if command == "/cancel":
            return self.cancel(chat_id, user_id, reply_to)
        if command == "/stats":
            return self.show_stats(chat_id, user_id, reply_to)
        self.tg.send(chat_id, M.WELCOME.format(n=self.config.daily_jobs,
                                               minutes=self.config.max_minutes),
                     reply_to=reply_to, markup=M.MENU)

    # -- the recording --------------------------------------------------
    def take_recording(self, chat_id, user_id, media, message):
        reply_to = message.get("message_id")
        if user_id in self.running:
            return self.tg.send(chat_id, M.ONE_AT_A_TIME, reply_to=reply_to, markup=M.MENU)
        if user_id in self.awaiting:
            # he sent another one before choosing; the newest wins
            self.awaiting.pop(user_id, None)

        blocked = self.limiter.check(user_id)
        if blocked:
            return self.tg.send(chat_id, blocked, reply_to=reply_to, markup=M.MENU)

        size = media.get("file_size") or 0
        if size and size > self.config.max_download_mb * 1024 * 1024:
            return self.tg.send(chat_id, M.TOO_BIG.format(mb=self.config.max_download_mb),
                                reply_to=reply_to, markup=M.MENU)

        self.awaiting[user_id] = {
            "chat_id": chat_id, "user_id": user_id, "media": media,
            "caption": message.get("caption") or "", "reply_to": reply_to,
        }
        self.tg.send(chat_id, M.ASK_MODE, reply_to=reply_to, markup=M.MODE_KEYBOARD)
        log.info("recording received from %s (%s bytes), waiting for the choice",
                 user_id, size)

    def take_deck(self, chat_id, user_id, deck, message):
        """Keep the slides until the recording arrives, then use them once."""
        try:
            path = self.tg.get_file(deck["file_id"])
            suffix = os.path.splitext(deck.get("file_name") or path)[1].lower() or ".pdf"
            if suffix not in DECK_EXT:
                self.tg.send(chat_id, M.SLIDES_BAD, reply_to=message.get("message_id"))
                return
            os.makedirs(self.pending_dir, exist_ok=True)
            target = os.path.join(self.pending_dir, "%s%s" % (user_id, suffix))
            self.tg.download(path, target, max_bytes=self.config.max_download_mb * 1024 * 1024)
            settings = self.store.settings(user_id)
            self.tg.send(chat_id, M.SLIDES_OK if settings["images"] else M.SLIDES_OFF,
                         reply_to=message.get("message_id"), markup=M.MENU)
            log.info("slides stored for %s", user_id)
        except Exception:                            # noqa: BLE001
            log.exception("could not take the slides")
            self._safe(chat_id, M.SLIDES_BAD, message.get("message_id"))

    def pending_deck(self, user_id):
        for suffix in DECK_EXT:
            path = os.path.join(self.pending_dir, "%s%s" % (user_id, suffix))
            if os.path.exists(path):
                return path
        return None

    # -- the buttons ----------------------------------------------------
    def on_callback(self, query):
        data = query.get("data") or ""
        message = query.get("message") or {}
        chat_id = (message.get("chat") or {}).get("id")
        message_id = message.get("message_id")
        user_id = (query.get("from") or {}).get("id")
        self.tg.answer_callback(query.get("id"))

        if data.startswith("mode:"):
            mode = data.split(":", 1)[1]
            job = self.awaiting.pop(user_id, None)
            if not job:
                self.tg.edit(chat_id, message_id,
                             "الطلب ده انتهى. ابعت الريكورد تاني وأنا أسألك.", markup=None)
                return
            if mode not in MODES:
                return
            self.tg.edit(chat_id, message_id,
                         "تمام ✅ " + M.MODE_NAMES[mode] + "\n" + M.PROGRESS_DOWNLOAD, markup=None)
            job["mode"] = mode
            job["progress_id"] = message_id
            self.running[user_id] = time.time()
            self.jobs.put(job)
            return

        if data.startswith("set:lang:"):
            lang = data.rsplit(":", 1)[1]
            self.store.set_lang(user_id, lang if lang in ("ar", "en") else "en")
            settings = self.store.settings(user_id)
            self.tg.edit(chat_id, message_id, M.settings_text(settings),
                         markup=M.settings_keyboard(settings))
            return

        if data.startswith("set:img:"):
            on = data.rsplit(":", 1)[1] == "1"
            self.store.set_images(user_id, on)
            settings = self.store.settings(user_id)
            self.tg.edit(chat_id, message_id, M.settings_text(settings),
                         markup=M.settings_keyboard(settings))
            return

    # -- settings, share, stats ----------------------------------------
    def show_settings(self, chat_id, user_id, reply_to=None):
        settings = self.store.settings(user_id)
        self.tg.send(chat_id, M.settings_text(settings), reply_to=reply_to,
                     markup=M.settings_keyboard(settings))

    def share(self, chat_id, reply_to=None):
        try:
            me = self.tg.get_me()
            username = me.get("username")
        except TelegramError:
            username = None
        if not username:
            return self.tg.send(chat_id, M.SHARE_NO_USERNAME, reply_to=reply_to, markup=M.MENU)
        link = "https://t.me/" + username
        self.tg.send(chat_id, M.SHARE.format(link=link), reply_to=reply_to, markup=M.MENU)

    def show_stats(self, chat_id, user_id, reply_to=None):
        used = self.store.usage_today(user_id)
        self.tg.send(chat_id, M.STATS.format(today=self.store.day_total(), mine=used["jobs"],
                                             left=self.limiter.remaining(user_id),
                                             limit=self.config.daily_jobs),
                     reply_to=reply_to, markup=M.MENU)

    def send_pictures(self, chat_id, user_id, name, reply_to=None):
        """The pictures of one lecture, from the books the site already has."""
        progress = self.tg.send(chat_id, M.IMAGES_WORKING.format(name=name), reply_to=reply_to)
        progress_id = progress["message_id"]
        books = library.Books(self.config.supabase_url, self.config.supabase_key,
                              self.config.book_cache, log=log.info)
        if not books.ready:
            self.tg.edit(chat_id, progress_id, M.IMAGES_NO_LIBRARY)
            return
        folder = os.path.join(self.config.work_dir, uuid.uuid4().hex)
        os.makedirs(folder, exist_ok=True)
        try:
            sections = books.figures(name, folder)
            if not sections:
                self.tg.edit(chat_id, progress_id, M.IMAGES_NONE.format(name=name))
                return
            count = sum(len(group["figures"]) for section in sections
                        for group in section["groups"])
            self.step(chat_id, progress_id, M.PROGRESS_RENDER)
            pdf = os.path.join(folder, "pictures.pdf")
            pages = images_pdf(name, sections, pdf,
                               chips=["%d figures" % count, "from the college book"],
                               fonts=self.fonts(), logo=self.config.logo)
            self.tg.send_document(chat_id, pdf, caption="🖼️ %s — %d صفحة" % (name, pages),
                                  reply_to=reply_to)
            self.tg.edit(chat_id, progress_id,
                         "✅ صور «%s» جاهزة — %d صورة في %d صفحة." % (name, count, pages))
        except Exception:                                # noqa: BLE001
            log.exception("pictures failed")
            self._safe(chat_id, M.FAILED, reply_to)
        finally:
            shutil.rmtree(folder, ignore_errors=True)

    def cancel(self, chat_id, user_id, reply_to=None):
        if user_id in self.awaiting_images:
            self.awaiting_images.discard(user_id)
            return self.tg.send(chat_id, M.CANCELLED, reply_to=reply_to, markup=M.MENU)
        if user_id in self.awaiting:
            self.awaiting.pop(user_id, None)
            return self.tg.send(chat_id, M.CANCELLED, reply_to=reply_to, markup=M.MENU)
        if user_id in self.running:
            # Free him immediately. The worker may still be inside a long network call and
            # only notices `cancelled` at its next checkpoint; leaving the flag alone made
            # the bot answer "you already have a job" for minutes after he pressed Cancel.
            self.cancelled.add(user_id)
            self.running.pop(user_id, None)
            return self.tg.send(chat_id, M.CANCELLED, reply_to=reply_to, markup=M.MENU)
        self.tg.send(chat_id, M.NOTHING_TO_CANCEL, reply_to=reply_to, markup=M.MENU)

    # -- polling --------------------------------------------------------
    def poll(self):
        offset = self._offset()
        log.info("listening")
        while not STOP.is_set():
            try:
                updates = self.tg.updates(offset=offset, timeout=25)
            except TelegramError as exc:
                log.warning("getUpdates failed: %s", exc)
                STOP.wait(3)
                continue
            for update in updates:
                offset = update["update_id"] + 1
                try:
                    self.handle(update)
                except Exception:                       # noqa: BLE001
                    log.exception("failed to handle an update")
                self._save_offset(offset)

    # -- the work -------------------------------------------------------
    def worker(self):
        while not STOP.is_set():
            try:
                job = self.jobs.get(timeout=1)
            except queue.Empty:
                continue
            try:
                self.process(job)
            except Cancelled:
                log.info("job cancelled by the student")
            except Exception:                           # noqa: BLE001
                log.exception("job failed")

    def stopping(self, user_id):
        if user_id in self.cancelled:
            raise Cancelled()
        if STOP.is_set():
            raise Cancelled()

    def step(self, chat_id, message_id, text):
        self.tg.edit(chat_id, message_id, text)
        self.tg.typing(chat_id)

    def process(self, job):
        chat_id, user_id, mode = job["chat_id"], job["user_id"], job["mode"]
        progress_id = job["progress_id"]
        settings = self.store.settings(user_id)
        folder = os.path.join(self.config.work_dir, uuid.uuid4().hex)
        os.makedirs(folder, exist_ok=True)
        try:
            media = job["media"]
            path = self.tg.get_file(media["file_id"])
            suffix = os.path.splitext(path)[1] or ".bin"
            audio = os.path.join(folder, "lecture" + suffix)
            self.tg.download(path, audio, max_bytes=self.config.max_download_mb * 1024 * 1024)
            self.stopping(user_id)

            seconds = duration_of(audio)
            if self.limiter.too_long(seconds):
                self.tg.edit(chat_id, progress_id, M.TOO_LONG.format(minutes=self.config.max_minutes))
                return

            self.step(chat_id, progress_id, M.STAGES)
            self.step(chat_id, progress_id, M.PROGRESS_CLEAN)
            _t = time.time()
            cleaned = audiomod.clean(audio, os.path.join(folder, "clean.m4a"), log=log.info)
            log.info("stage clean: %.1fs", time.time() - _t)
            self.step(chat_id, progress_id, M.PROGRESS_START.format(minutes=int((seconds or 0) / 60)))

            def on_progress(part, total):
                if total > 1:
                    self.step(chat_id, progress_id, M.PROGRESS_PART.format(part=part, total=total))
                else:
                    self.tg.typing(chat_id)

            _t = time.time()
            text = self.groq.transcribe(cleaned, folder, chunk_seconds=self.config.chunk_seconds,
                                        on_progress=on_progress)
            log.info("stage transcribe: %.1fs (%d words)", time.time() - _t, len(text.split()))
            if self.config.restore_terms:
                text = apply_terms(text)      # "الأوفري" comes back as "ovary"
            if not text.strip():
                self.tg.edit(chat_id, progress_id, M.EMPTY)
                return
            self.stopping(user_id)

            words = len(text.split())
            title = job["caption"].strip() or "Lecture Note"
            # plain words: the PDF fonts carry no emoji, the Telegram message does
            chips = ["%s min" % fmt_duration(seconds), "%s words" % "{:,}".format(words),
                     "images " + ("on" if settings["images"] else "off")]
            pdf = os.path.join(folder, "lecture.pdf")
            deck = self.pending_deck(user_id) if settings["images"] else None

            if mode == "verbatim":
                self.step(chat_id, progress_id, M.PROGRESS_RENDER)
                pages = verbatim_pdf(text, seconds or 0, pdf, title=title,
                                     subtitle="التفريغ الحرفي، بكلام الدكتور زي ما اتقال",
                                     chips=chips, fonts=self.fonts(), logo=self.config.logo,
                                     meta=[M.META_VERBATIM, "%s %s" % (M.META_DURATION,
                                                                       fmt_duration(seconds)),
                                           "%s %s" % (M.META_WORDS, "{:,}".format(words))])
                what = M.WHAT_VERBATIM
            elif mode == "questions":
                self.step(chat_id, progress_id, M.PROGRESS_QUESTIONS)
                pairs = self.build_questions(text, settings["lang"])
                if not pairs:
                    self.tg.edit(chat_id, progress_id, M.EMPTY)
                    return
                self.step(chat_id, progress_id, M.PROGRESS_RENDER)
                pages = questions_pdf(pairs, pdf, title=title,
                                      subtitle="What she stressed in the lecture",
                                      chips=chips, fonts=self.fonts(), logo=self.config.logo,
                                      strip=(M.STRIP_QUESTIONS if settings["lang"] == "en"
                                             else M.STRIP_QUESTIONS_AR),
                                      said=M.SAID_DOCTOR,
                                      answer=(M.LABEL_ANSWER if settings["lang"] == "en"
                                              else M.LABEL_ANSWER_AR))
                what = M.WHAT_QUESTIONS
            else:
                self.step(chat_id, progress_id, M.PROGRESS_NOTE)
                document = self.build_document(text, settings["lang"], audio)
                if document is None or document.is_empty:
                    self.tg.edit(chat_id, progress_id, M.EMPTY)
                    return
                document.title = title
                document.unclear = self.unclear(audio)
                if settings["images"]:
                    # the college book first; the lecture's own deck fills what it does not cover
                    books = library.Books(self.config.supabase_url, self.config.supabase_key,
                                          self.config.book_cache, log=log.info)
                    if books.ready:
                        try:
                            placed = figures.attach_books(document, books, folder, log=log.info)
                            log.info("placed %d figure(s) from the books", placed)
                        except Exception:            # noqa: BLE001
                            log.exception("the books could not be read; the note goes on")
                    if deck:
                        try:
                            placed = figures.attach(document, deck, folder)
                            log.info("placed %d figure(s) from the deck", placed)
                        except Exception:            # noqa: BLE001
                            log.exception("the deck could not be read; the note goes without pictures")
                self.step(chat_id, progress_id, M.PROGRESS_RENDER)
                pages = note_pdf(document, pdf, chips, subtitle="مذكرة محاضرة",
                                 unclear=document.unclear, fonts=self.fonts(),
                                 logo=self.config.logo)
                what = M.WHAT_MEDICAL
            self.stopping(user_id)

            self.step(chat_id, progress_id, M.PROGRESS_SEND)
            self.tg.send_document(chat_id, pdf,
                                  caption=M.DONE_CAPTION.format(title=title, pages=pages),
                                  reply_to=job["reply_to"])
            self.tg.edit(chat_id, progress_id,
                         M.DONE.format(duration=fmt_duration(seconds),
                                       words="{:,}".format(words),
                                       images="مفعّلة ✅" if settings["images"] else "مقفولة ⛔",
                                       what=what))
            self.limiter.record(user_id, seconds)
            log.info("done: %s, %d pages, %d words", mode, pages, words)
        except Cancelled:
            log.info("the student cancelled the job")
            self._safe(chat_id, M.CANCELLED, job["reply_to"])
        except TelegramError as exc:
            log.warning("telegram error: %s", exc)
            self._safe(chat_id, M.FAILED, job["reply_to"])
        except GroqError as exc:
            log.warning("groq error: %s", exc)
            self._safe(chat_id, M.BUSY_SERVICE if getattr(exc, "status", None) == 429 else M.FAILED,
                       job["reply_to"])
        except Exception:                                # noqa: BLE001
            log.exception("unexpected failure")
            self._safe(chat_id, M.FAILED, job["reply_to"])
        finally:
            self.running.pop(user_id, None)
            self.cancelled.discard(user_id)
            shutil.rmtree(folder, ignore_errors=True)    # the recording does not stay
            deck = self.pending_deck(user_id)
            if deck:
                try:
                    os.remove(deck)                      # the slides do not stay either
                except OSError:
                    pass

    # -- building -------------------------------------------------------
    def fonts(self):
        return {"inter": self.config.font_inter, "serif": self.config.font_serif,
                "naskh": self.config.font_naskh, "naskh_bold": self.config.font_naskh_bold}

    def unclear(self, audio_path):
        from app.note import _silences
        try:
            return list(_silences(audio_path))
        except Exception:                                # noqa: BLE001
            return []

    def build_document(self, text, lang, audio_path=None):
        """The note: written by the model, checked against her words, never invented."""
        if lang == "en":
            # Small parts, many of them: a long part makes the model answer past its token
            # ceiling and the reply comes back cut in half. Eight parts on a 34-minute lecture
            # gave 71 checked points; three gave 40.
            parts = int(os.environ.get("NOTE_CHUNK_SENTENCES", "40"))
            document, dropped = note_en.build(text, self.groq, pause=self.pause,
                                              log=log.info, lang="en", chunk_sentences=parts)
            if document is not None:
                log.info("english note: %d blocks kept, %d dropped", document.kept,
                         document.dropped)
                return document
        note = None
        try:
            note = note_flow.build_from_model(text, self.groq, pause=self.pause,
                                              log=log.info)
        except Exception as exc:                         # noqa: BLE001
            log.info("model note failed (%s), falling back to the extractor", exc)
        if note is None or note.is_empty:
            note = note_flow.build(text)
        note.lang = "ar"
        return docmod.from_note(note)

    def build_questions(self, text, lang):
        pairs = []
        try:
            pairs = note_en.build_questions(text, self.groq, pause=self.pause,
                                            log=log.info, lang=lang)
        except Exception as exc:                         # noqa: BLE001
            log.info("questions failed (%s)", exc)
        if pairs:
            return pairs
        note = note_flow.build(text)
        return note_flow.questions(note)

    def _safe(self, chat_id, text, reply_to):
        try:
            self.tg.send(chat_id, text, reply_to=reply_to, markup=M.MENU)
        except Exception:                                # noqa: BLE001
            pass

    # -- housekeeping ---------------------------------------------------
    def sweep(self):
        """Delete what a crash left behind, including the Bot API server's own copies."""
        cutoff = time.time() - self.config.retention_hours * 3600
        for name in os.listdir(self.config.work_dir):
            path = os.path.join(self.config.work_dir, name)
            try:
                if os.path.isdir(path) and os.path.getmtime(path) < cutoff:
                    shutil.rmtree(path, ignore_errors=True)
            except OSError:
                pass
        root = self.config.botapi_dir
        if os.path.isdir(root):
            for base, _dirs, files in os.walk(root):
                for name in files:
                    path = os.path.join(base, name)
                    try:
                        if os.path.getmtime(path) < cutoff:
                            os.remove(path)
                    except OSError:
                        pass

    def clear_stale_jobs(self):
        """A restart or a hung request must not leave the user blocked forever."""
        now = time.time()
        for user_id, started in list(self.running.items()):
            if now - float(started or 0) > self.stale_after:
                self.running.pop(user_id, None)
                log.warning("cleared a job that ran over %d minutes (user %s)",
                            self.stale_after // 60, user_id)

    def sweep_forever(self):
        while not STOP.is_set():
            try:
                self.sweep()
            except Exception:                            # noqa: BLE001
                log.exception("sweep failed")
            STOP.wait(1800)

    def run(self):
        threading.Thread(target=self.worker, daemon=True).start()
        threading.Thread(target=self.sweep_forever, daemon=True).start()
        self.clear_stale_jobs()
        self.poll()
        STOP.set()


def main():
    logging.basicConfig(level=os.environ.get("LOG_LEVEL", "INFO"),
                        format="%(asctime)s %(levelname)s %(message)s")
    config = Config()
    problems = config.check()
    if problems:
        for p in problems:
            log.error("missing configuration: %s", p)
        return 2
    if not ffmpeg_bin():
        log.warning("ffmpeg is not installed: long recordings cannot be split")
    bot = MedsiaBot(config)
    signal.signal(signal.SIGTERM, lambda *_: STOP.set())
    signal.signal(signal.SIGINT, lambda *_: STOP.set())

    polling = os.environ.get("POLLING", "").strip().lower() in ("1", "on", "yes", "true")
    url = "" if polling else webhook.public_url()
    if url:
        secret = os.environ.get("WEBHOOK_SECRET", "")
        door = webhook.serve(bot, secret=secret)
        if door:
            log.info("webhook door open on port %s", door.server_address[1])
        threading.Thread(target=bot.worker, daemon=True).start()
        threading.Thread(target=bot.sweep_forever, daemon=True).start()
        try:
            webhook.register(bot, url, secret=secret)
            log.info("webhook registered at %s", url)
        except Exception:                                   # noqa: BLE001
            log.exception("could not register the webhook")
        while not STOP.is_set():
            STOP.wait(5)
        return 0

    if polling:
        # A sleeping free host answers the webhook with 502 and Telegram throws that update
        # away. With no webhook set, Telegram keeps the update in its queue for a day, so the
        # poller below picks it up as soon as the container is awake again.
        try:
            bot.tg._call("deleteWebhook", {"drop_pending_updates": False})
            log.info("long polling: webhook removed, Telegram queues updates while we sleep")
        except Exception:                               # noqa: BLE001
            log.exception("could not remove the webhook")

    door = health.serve(status={"status": "ok", "bot": config.brand})
    if door:
        log.info("health door open on port %s", door.server_address[1])
    bot.run()
    return 0


if __name__ == "__main__":
    sys.exit(main())
