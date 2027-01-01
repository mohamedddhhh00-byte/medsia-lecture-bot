# -*- coding: utf-8 -*-
"""What the bot must do, tested without Telegram and without spending a single call."""
import os
import shutil
import sys
import tempfile
import time
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)

import bot as botmod                                    # noqa: E402
from app import messages_ar as M                        # noqa: E402
from app.config import Config                           # noqa: E402
from app.note import flat                               # noqa: E402
from app.note2 import squash                            # noqa: E402
from app.store import Store                             # noqa: E402

TRANSCRIPT = open(os.path.join(HERE, "fixtures_transcript.txt"), encoding="utf-8").read()
TRANSCRIPT = " ".join(TRANSCRIPT.split("Transcript:", 1)[1].split())
FONT_R = os.path.join(ROOT, "assets", "NotoNaskhArabic-Regular.ttf")
FONT_B = os.path.join(ROOT, "assets", "NotoNaskhArabic-Bold.ttf")
FONT_S = os.path.join(ROOT, "assets", "DejaVuSans.ttf")
FONT_SB = os.path.join(ROOT, "assets", "DejaVuSans-Bold.ttf")
FONTS = {"inter": os.path.join(ROOT, "assets", "Inter.woff2"),
         "serif": os.path.join(ROOT, "assets", "SourceSerif4.woff2"),
         "naskh": os.path.join(ROOT, "assets", "NotoNaskhArabic.woff2"),
         "naskh_bold": os.path.join(ROOT, "assets", "NotoNaskhArabic-Bold.ttf")}
LOGO = os.path.join(ROOT, "assets", "medsia-logo.png")

# sentences of the fixture, quoted the way the model must quote them
Q_OVARY = "الـ ovary ده organ صغير شكله زي اللوزة، موجود في الـ pelvis على جنب الـ uterus."
Q_LIGAMENT = "مهم جدا إن الـ broad ligament بيغطي الـ uterus والـ fallopian tube والـ ovary."
Q_SUPPLY = ("الـ blood supply للـ ovary من الـ ovarian artery اللي طالعة من الـ aorta، "
            "والـ uterus من الـ uterine artery اللي طالعة من الـ internal iliac.")
Q_URETER = ("خد بالك إن الـ ureter بيعدي تحت الـ broad ligament وقريب من الـ cervix، "
            "ودي نقطة مهمة في الـ surgery.")


class FakeTelegram:
    def __init__(self):
        self.sent, self.edits, self.docs, self.typing_calls = [], [], [], 0
        self.callbacks, self.deleted = [], []
        self._next_id = 100

    def send(self, chat_id, text, reply_to=None, markup=None):
        self._next_id += 1
        self.sent.append({"chat_id": chat_id, "text": text, "reply_to": reply_to,
                          "markup": markup, "message_id": self._next_id})
        return {"message_id": self._next_id}

    def edit(self, chat_id, message_id, text, markup=None):
        self.edits.append(text)
        return {"message_id": message_id}

    def answer_callback(self, callback_id, text=None):
        self.callbacks.append(callback_id)
        return True

    def delete(self, chat_id, message_id):
        self.deleted.append(message_id)
        return True

    def send_document(self, chat_id, path, caption=None, reply_to=None):
        with open(path, "rb") as f:
            data = f.read()
        self.docs.append({"chat_id": chat_id, "bytes": len(data), "caption": caption,
                          "path": path})
        return {"message_id": 999}

    def typing(self, chat_id, action="upload_document"):
        self.typing_calls += 1

    def get_file(self, file_id):
        return "voice/lecture.oga"

    def download(self, file_path, dest, max_bytes=None):
        with open(dest, "wb") as f:
            f.write(b"fake audio")
        return 10

    def get_me(self):
        return {"username": "medsia_bot", "first_name": "Medsia"}

    def updates(self, offset=None, timeout=25):
        return []


class FakeGroq:
    """Answers like the real one, but offline. One invented block on purpose."""
    def __init__(self, invented=False, empty=False):
        self.calls = 0
        self.invented = invented
        self.empty = empty

    def transcribe(self, path, workdir, chunk_seconds=600, on_progress=None):
        if on_progress:
            on_progress(1, 1)
        return TRANSCRIPT

    def chat_json(self, system, user, attempts=3, max_tokens=1500):
        import json
        self.calls += 1
        if self.empty:
            return "{}"
        if "questions" in user and "examiner" in user:
            return json.dumps({"questions": [
                {"question": "What does the broad ligament cover?",
                 "answer": "It covers the uterus, the fallopian tube and the ovary.",
                 "quote": Q_LIGAMENT},
            ]}, ensure_ascii=False)
        blocks = [
            {"chapter": "The ovary", "topic": "Position", "kind": "bullet",
             "text": "The ovary is a small organ in the pelvis beside the uterus.",
             "quote": Q_OVARY},
            {"chapter": "The ovary", "topic": "Ligaments", "kind": "important",
             "text": "The broad ligament covers the uterus, the fallopian tube and the ovary.",
             "quote": Q_LIGAMENT},
            {"chapter": "The ovary", "topic": "Blood supply", "kind": "table",
             "head": ["Structure", "Artery"],
             "rows": [{"cells": ["Ovary", "ovarian artery"], "quote": Q_SUPPLY},
                      {"cells": ["Uterus", "uterine artery"], "quote": Q_SUPPLY}]},
        ]
        if self.invented:
            blocks.append({"chapter": "The ovary", "topic": "Blood supply", "kind": "bullet",
                           "text": "The ovary takes its blood from the renal artery.",
                           "quote": "الـ ovary بياخد دمه من الـ renal artery على طول"})
        return json.dumps({"blocks": blocks}, ensure_ascii=False)


class FakeArabicGroq(FakeGroq):
    """The Arabic model path: her own sentences, grouped."""
    def chat_json(self, system, user, attempts=3, max_tokens=1500):
        import json
        self.calls += 1
        if "questions" in user and "examiner" in user:
            return "{}"
        return json.dumps({"sections": [{"term": "Ovary", "label": "الشكل",
                                         "paragraphs": [[
            "الـ ovary ده organ صغير شكله زي اللوزة، موجود في الـ pelvis على جنب الـ uterus",
            "الـ fallopian tube ده tube بيوصل بين الـ ovary والـ uterus"]]}],
            "stressed": []}, ensure_ascii=False)


class BotTest(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp(prefix="medsia-test-")
        os.environ["TELEGRAM_BOT_TOKEN"] = "123:TEST"
        os.environ["GROQ_API_KEY"] = "gsk_test"
        os.environ["DATA_DIR"] = self.dir
        os.environ["DAILY_JOB_LIMIT"] = "3"
        os.environ["MAX_RECORDING_MINUTES"] = "175"
        os.environ["RETENTION_HOURS"] = "2"
        os.environ["NOTE_PAUSE_SECONDS"] = "0"
        self.config = Config()
        self.bot = botmod.MedsiaBot(self.config)
        self.tg = FakeTelegram()
        self.bot.tg = self.tg
        self.bot.groq = FakeGroq()
        self._duration = botmod.duration_of
        botmod.duration_of = lambda p: 2050.0
        self._note_pdf, self._questions_pdf, self._verbatim_pdf = (
            botmod.note_pdf, botmod.questions_pdf, botmod.verbatim_pdf)
        self.rendered = []

        def fake_note(document, out_path, meta, **kw):
            self.rendered.append(("note", document, meta))
            with open(out_path, "wb") as handle:
                handle.write(b"%PDF-1.4 fake")
            return 3

        def fake_questions(pairs, out_path, **kw):
            self.rendered.append(("questions", pairs, kw.get("meta")))
            with open(out_path, "wb") as handle:
                handle.write(b"%PDF-1.4 fake")
            return 2

        def fake_verbatim(text, duration, out_path, **kw):
            self.rendered.append(("verbatim", text, kw.get("meta")))
            with open(out_path, "wb") as handle:
                handle.write(b"%PDF-1.4 fake")
            return 5

        botmod.note_pdf, botmod.questions_pdf, botmod.verbatim_pdf = (
            fake_note, fake_questions, fake_verbatim)

    def tearDown(self):
        botmod.duration_of = self._duration
        botmod.note_pdf, botmod.questions_pdf, botmod.verbatim_pdf = (
            self._note_pdf, self._questions_pdf, self._verbatim_pdf)
        shutil.rmtree(self.dir, ignore_errors=True)
        os.environ.pop("DATA_DIR", None)
        os.environ.pop("NOTE_PAUSE_SECONDS", None)

    # -- helpers --------------------------------------------------------
    def _voice_update(self, user_id=555001, file_size=3 * 1024 * 1024, update_id=1):
        return {"update_id": update_id,
                "message": {"message_id": update_id, "chat": {"id": user_id},
                            "from": {"id": user_id},
                            "voice": {"file_id": "voice-1", "file_size": file_size,
                                      "duration": 2050, "mime_type": "audio/ogg"}}}

    def _text_update(self, text, user_id=555001, update_id=2):
        return {"update_id": update_id,
                "message": {"message_id": update_id, "chat": {"id": user_id},
                            "from": {"id": user_id}, "text": text}}

    def _callback(self, data, user_id=555001, message_id=10):
        return {"update_id": 3, "callback_query": {
            "id": "cb-" + data, "data": data, "from": {"id": user_id},
            "message": {"message_id": message_id, "chat": {"id": user_id}}}}

    def _choose(self, mode, user_id=555001):
        self.bot.handle(self._voice_update(user_id=user_id))
        self.bot.handle(self._callback("mode:" + mode, user_id=user_id))
        return self.bot.jobs.get(timeout=1)

    # -- the shape Flow has ---------------------------------------------
    def test_a_recording_asks_what_he_wants_before_any_work(self):
        self.bot.handle(self._voice_update())
        self.assertEqual(self.tg.sent[-1]["text"], M.ASK_MODE)
        keyboard = self.tg.sent[-1]["markup"]["inline_keyboard"]
        labels = [button["text"] for row in keyboard for button in row]
        self.assertEqual(labels, [M.MODE_MEDICAL, M.MODE_QUESTIONS, M.MODE_VERBATIM])
        self.assertTrue(self.bot.jobs.empty(), "nothing may run before he chooses")
        self.assertEqual(self.bot.groq.calls, 0)

    def test_each_button_builds_its_own_document(self):
        for mode, kind in (("medical", "note"), ("questions", "questions"),
                           ("verbatim", "verbatim")):
            self.setUp()
            self.bot.process(self._choose(mode))
            self.assertEqual(self.rendered[0][0], kind)
            self.assertEqual(len(self.tg.docs), 1, "he must get his PDF")

    def test_the_done_message_names_the_duration_words_and_images(self):
        self.bot.process(self._choose("medical"))
        done = self.tg.edits[-1]
        self.assertIn("34:10", done)
        self.assertIn("مدة التسجيل", done)
        self.assertIn("الكلمات", done)
        self.assertIn("الصور", done)
        self.assertNotIn("{", done, "no raw template may reach him")

    def test_the_medical_note_has_chapters_topics_and_a_table(self):
        self.bot.process(self._choose("medical"))
        kind, document, meta = self.rendered[0]
        self.assertTrue(document.chapters)
        blocks = [b["kind"] for b in document.blocks()]
        self.assertIn("table", blocks)
        self.assertIn("important", blocks)
        self.assertIn("34:10", " ".join(meta))

    def test_the_english_note_drops_what_she_did_not_say(self):
        self.bot.groq = FakeGroq(invented=True)
        self.bot.process(self._choose("medical"))
        kind, document, meta = self.rendered[0]
        text = " ".join(b.get("text", "") for b in document.blocks())
        self.assertNotIn("renal artery", text)

    def test_a_stranger_is_served_with_no_invite_code(self):
        self.bot.process(self._choose("medical", user_id=987654321))
        self.assertEqual(len(self.tg.docs), 1, "the stranger must get a PDF")
        everything = " ".join([s["text"] for s in self.tg.sent] + self.tg.edits +
                              [d.get("caption") or "" for d in self.tg.docs])
        self.assertIn("المذكرة", everything)
        self.assertNotIn("{", everything)

    def test_a_text_message_gets_the_welcome_and_the_menu(self):
        self.bot.handle(self._text_update("hi"))
        self.assertIn("3", self.tg.sent[0]["text"])
        self.assertIn("مسموح لك تشارك التسجيل", self.tg.sent[0]["text"])
        self.assertEqual(self.tg.sent[0]["markup"], M.MENU)

    def test_the_menu_buttons_answer(self):
        for label in (M.MENU_MEDICAL, M.MENU_IMAGES, M.MENU_SHARE, M.MENU_SETTINGS,
                      M.MENU_STATS):
            self.bot.handle(self._text_update(label))
            self.assertTrue(self.tg.sent[-1]["text"].strip(), label)
            self.assertNotIn("{", self.tg.sent[-1]["text"], label)

    def test_share_sends_the_bot_link(self):
        self.bot.handle(self._text_update(M.MENU_SHARE))
        self.assertIn("https://t.me/medsia_bot", self.tg.sent[-1]["text"])

    def test_the_settings_switch_language_and_images(self):
        self.bot.handle(self._text_update(M.MENU_SETTINGS))
        self.assertIn("الإعدادات", self.tg.sent[-1]["text"])
        self.bot.handle(self._callback("set:lang:ar"))
        self.assertEqual(self.bot.store.settings(555001)["lang"], "ar")
        self.bot.handle(self._callback("set:img:0"))
        self.assertEqual(self.bot.store.settings(555001)["images"], 0)

    def test_cancel_before_choosing_drops_the_request(self):
        self.bot.handle(self._voice_update())
        self.bot.handle(self._text_update("/cancel"))
        self.assertEqual(self.tg.sent[-1]["text"], M.CANCELLED)
        self.assertNotIn(555001, self.bot.awaiting)

    def test_cancel_while_running_stops_the_job(self):
        job = self._choose("medical")
        self.bot.cancelled.add(555001)
        self.bot.process(job)
        self.assertEqual(self.tg.docs, [], "a cancelled job sends nothing")
        self.assertIn(M.CANCELLED, [s["text"] for s in self.tg.sent])

    def test_one_request_at_a_time(self):
        job = self._choose("medical")
        self.bot.handle(self._voice_update(update_id=5))
        self.assertEqual(self.tg.sent[-1]["text"], M.ONE_AT_A_TIME)
        self.assertTrue(self.bot.jobs.empty())
        self.bot.process(job)

    # -- light abuse protection ------------------------------------------
    def test_the_fourth_recording_today_is_refused_politely(self):
        for i in range(3):
            self.bot.process(self._choose("verbatim"))
        self.assertEqual(len(self.tg.docs), 3)
        before = len(self.tg.sent)
        self.bot.handle(self._voice_update(update_id=99))
        self.assertEqual(len(self.tg.sent), before + 1)
        self.assertIn("وصلت للحد اليومي", self.tg.sent[-1]["text"])
        self.assertTrue(self.bot.jobs.empty())

    def test_a_recording_over_the_length_is_refused_before_transcription(self):
        botmod.duration_of = lambda p: 176 * 60.0
        self.bot.process(self._choose("medical"))
        self.assertEqual(self.tg.docs, [])
        self.assertIn("أطول من", self.tg.edits[-1])
        self.assertEqual(self.bot.groq.calls, 0)

    def test_a_file_over_300mb_is_refused_before_download(self):
        self.bot.handle(self._voice_update(file_size=320 * 1024 * 1024))
        self.assertIn("ميجا", self.tg.sent[-1]["text"])
        self.assertTrue(self.bot.jobs.empty())

    # -- the recording does not stay -------------------------------------
    def test_the_audio_is_deleted_after_success(self):
        self.bot.process(self._choose("medical"))
        self.assertEqual(os.listdir(self.config.work_dir), [])

    def test_the_audio_is_deleted_after_failure(self):
        class Broken(FakeGroq):
            def transcribe(self, *a, **k):
                raise RuntimeError("boom")
        self.bot.groq = Broken()
        self.bot.process(self._choose("medical"))
        self.assertEqual(os.listdir(self.config.work_dir), [])
        self.assertIn("مقدرتش", self.tg.sent[-1]["text"])

    def test_the_sweep_removes_what_a_crash_left_behind(self):
        old = os.path.join(self.config.work_dir, "left-over")
        os.makedirs(old)
        with open(os.path.join(old, "lecture.m4a"), "wb") as f:
            f.write(b"x")
        stamp = time.time() - 5 * 3600
        os.utime(old, (stamp, stamp))
        fresh = os.path.join(self.config.work_dir, "in-flight")
        os.makedirs(fresh)
        self.bot.sweep()
        self.assertFalse(os.path.exists(old))
        self.assertTrue(os.path.exists(fresh))

    def test_the_sweep_also_clears_the_bot_api_servers_copies(self):
        os.makedirs(os.path.join(self.config.botapi_dir, "123", "voice"), exist_ok=True)
        stale = os.path.join(self.config.botapi_dir, "123", "voice", "lecture.oga")
        with open(stale, "wb") as f:
            f.write(b"x")
        stamp = time.time() - 5 * 3600
        os.utime(stale, (stamp, stamp))
        fresh = os.path.join(self.config.botapi_dir, "123", "voice", "new.oga")
        with open(fresh, "wb") as f:
            f.write(b"y")
        self.bot.sweep()
        self.assertFalse(os.path.exists(stale))
        self.assertTrue(os.path.exists(fresh))

    def test_nothing_but_a_counter_and_his_settings_are_stored(self):
        self.bot.process(self._choose("medical"))
        with open(self.config.db_path, "rb") as f:
            raw = f.read()
        self.assertNotIn("fallopian".encode(), raw)
        self.assertNotIn(b"voice/lecture", raw)


class TermsTest(unittest.TestCase):
    def test_a_transliterated_term_comes_back_in_latin(self):
        from app.terms import apply_terms
        text = "عندي الاوفري على جنب الـ uterus، والـ فالوبيان تيوب بيوصل بينهم."
        out = apply_terms(text)
        self.assertIn("ovary", out)
        self.assertNotIn("الاوفري", out)

    def test_plain_arabic_is_left_alone(self):
        from app.terms import apply_terms
        text = "طيب خلاص كده، نشوف اللي بعده."
        self.assertEqual(apply_terms(text), text)


class SlidesTest(unittest.TestCase):
    def test_figures_come_from_the_deck_and_the_logo_does_not(self):
        import io
        import zipfile
        from PIL import Image
        from app import doc as docmod, figures, slides

        def figure(colour):
            img = Image.new("RGB", (700, 520), "white")
            for x in range(120, 580):
                for y in range(90, 430):
                    img.putpixel((x, y), colour)
            out = io.BytesIO()
            img.save(out, format="PNG")
            return out.getvalue()

        deck = os.path.join(tempfile.mkdtemp(), "lecture.pptx")
        logo = figure((11, 83, 148))
        with zipfile.ZipFile(deck, "w") as z:
            z.writestr("[Content_Types].xml", "<?xml version='1.0'?><Types/>")
            for n, (fig, title) in enumerate([(figure((201, 160, 220)), "Ovary relations"),
                                              (figure((159, 197, 232)), "Uterus parts")], start=1):
                z.writestr("ppt/slides/slide%d.xml" % n, "<a:t>%s</a:t>" % title)
                z.writestr("ppt/slides/_rels/slide%d.xml.rels" % n,
                           '<Relationship Target="../media/image%d.png"/>' % n)
                z.writestr("ppt/media/image%d.png" % n, fig)
                z.writestr("ppt/media/logo%d.png" % n, logo)

        items = slides.figures(slides.load(deck))
        self.assertEqual(len(items), 2, "two figures, the repeated logo dropped")

        document = docmod.Document(lang="en")
        document.add("The ovary", "Ovary relations", {"kind": "bullet", "text": "x"})
        document.add("The ovary", "Uterus parts", {"kind": "bullet", "text": "y"})
        placed = figures.attach(document, deck, tempfile.mkdtemp())
        self.assertEqual(placed, 2, "each figure lands under the topic its slide talks about")
        self.assertTrue(list(document.images()))


class VerifyTest(unittest.TestCase):
    def test_a_sentence_without_its_quote_is_dropped(self):
        from app import verify
        checker = verify.Checker(TRANSCRIPT)
        self.assertTrue(checker.check(
            "The ovary is a small organ in the pelvis beside the uterus.", Q_OVARY)[0])
        ok, why = checker.check("The ovary takes its blood from the renal artery.",
                                "الـ ovary بياخد دمه من الـ renal artery على طول")
        self.assertFalse(ok)
        self.assertEqual(why, "no quote from the lecture")
        ok, why = checker.check("The uterus receives the uterine artery from the internal iliac.",
                                "الـ vagina ده canal عضلي بيوصل من الـ cervix لبره.")
        self.assertFalse(ok)
        self.assertIn("terms are in the quote", why)


class DocumentTest(unittest.TestCase):
    def test_the_hierarchy_is_chapter_topic_subtopic(self):
        from app import note_en
        document, dropped = note_en.build(TRANSCRIPT, FakeGroq(), pause=0,
                                          log=lambda *a: None, lang="en")
        self.assertEqual(len(dropped), 0)
        self.assertEqual(document.chapters[0]["title"], "The ovary")
        titles = [t["title"] for t in document.chapters[0]["topics"]]
        self.assertEqual(titles, ["Position", "Ligaments", "Blood supply"])
        kinds = [b["kind"] for b in document.blocks()]
        self.assertEqual(kinds, ["bullet", "important", "table"])

    def test_the_table_rows_are_checked_one_by_one(self):
        from app import note_en
        groq = FakeGroq()
        groq.chat_json = lambda *a, **k: (
            '{"blocks": [{"chapter": "C", "topic": "T", "kind": "table", '
            '"head": ["Structure", "Artery"], "rows": ['
            '{"cells": ["Ovary", "ovarian artery"], "quote": "%s"},'
            '{"cells": ["Kidney", "renal artery"], "quote": "الـ kidney بتاخد دمها من الـ renal artery"}]}]}'
            % Q_SUPPLY)
        document, dropped = note_en.build(TRANSCRIPT, groq, pause=0, log=lambda *a: None)
        self.assertIsNone(document, "one good row is not a table")
        self.assertEqual(len(dropped), 1)

    def test_a_model_that_gives_nothing_gives_nothing(self):
        from app import note_en
        document, dropped = note_en.build(TRANSCRIPT, FakeGroq(empty=True), pause=0,
                                          log=lambda *a: None)
        self.assertIsNone(document)
        self.assertEqual(dropped, [])


class PicturesTest(unittest.TestCase):
    """صور على محاضرة: a lecture name in, a pictures PDF out."""

    def setUp(self):
        self.dir = tempfile.mkdtemp(prefix="medsia-pics-")
        os.environ["TELEGRAM_BOT_TOKEN"] = "1:x"
        os.environ["GROQ_API_KEY"] = "g"
        os.environ["DATA_DIR"] = self.dir
        self.config = Config()
        self.bot = botmod.MedsiaBot(self.config)
        self.tg = FakeTelegram()
        self.bot.tg = self.tg
        self.rendered = []
        self._images_pdf = botmod.images_pdf

        def fake_images(title, sections, out_path, **kw):
            self.rendered.append((title, sections))
            with open(out_path, "wb") as handle:
                handle.write(b"%PDF-1.4 fake")
            return 2

        botmod.images_pdf = fake_images
        self.figure = os.path.join(self.dir, "fig.png")
        from PIL import Image
        Image.new("RGB", (500, 400), (200, 210, 205)).save(self.figure)

    def tearDown(self):
        botmod.images_pdf = self._images_pdf
        shutil.rmtree(self.dir, ignore_errors=True)

    def _with_library(self, sections):
        class FakeBooks:
            ready = True

            def __init__(self, *a, **k):
                pass

            def figures(self, name, folder, limit=14):
                return sections

        botmod.library.Books = FakeBooks

    def test_the_menu_asks_for_a_lecture_name(self):
        self.bot.handle({"update_id": 1, "message": {"message_id": 1, "chat": {"id": 42},
                                                     "from": {"id": 42},
                                                     "text": M.MENU_IMAGES}})
        self.assertEqual(self.tg.sent[-1]["text"], M.IMAGES_NAME)

    def test_a_lecture_name_comes_back_as_pictures(self):
        sections = [{"number": "01", "title": "Anatomy and Histology",
                     "groups": [{"title": "Gross Anatomy",
                                 "figures": [{"path": self.figure,
                                              "caption": "Location of the adrenal glands"}]}]}]
        self._with_library(sections)
        self.bot.handle({"update_id": 1, "message": {"message_id": 1, "chat": {"id": 42},
                                                     "from": {"id": 42},
                                                     "text": M.MENU_IMAGES}})
        self.bot.handle({"update_id": 2, "message": {"message_id": 2, "chat": {"id": 42},
                                                     "from": {"id": 42},
                                                     "text": "Adrenal gland"}})
        self.assertEqual(len(self.tg.docs), 1)
        self.assertEqual(self.rendered[0][0], "Adrenal gland")
        self.assertIn("صورة", self.tg.edits[-1] + self.tg.docs[0]["caption"])

    def test_an_unknown_lecture_is_named_back_to_him(self):
        self._with_library([])
        self.bot.handle({"update_id": 1, "message": {"message_id": 1, "chat": {"id": 42},
                                                     "from": {"id": 42},
                                                     "text": M.MENU_IMAGES}})
        self.bot.handle({"update_id": 2, "message": {"message_id": 2, "chat": {"id": 42},
                                                     "from": {"id": 42}, "text": "Nonsense"}})
        self.assertEqual(self.tg.docs, [])
        self.assertIn("Nonsense", self.tg.edits[-1])

    def test_without_the_library_he_is_told_so(self):
        class NoBooks:
            ready = False

            def __init__(self, *a, **k):
                pass

        botmod.library.Books = NoBooks
        self.bot.handle({"update_id": 1, "message": {"message_id": 1, "chat": {"id": 42},
                                                     "from": {"id": 42},
                                                     "text": M.MENU_IMAGES}})
        self.bot.handle({"update_id": 2, "message": {"message_id": 2, "chat": {"id": 42},
                                                     "from": {"id": 42}, "text": "The ovary"}})
        self.assertEqual(self.tg.docs, [])
        self.assertIn("مكتبة الكتب", self.tg.edits[-1])


class LibraryTest(unittest.TestCase):
    def test_the_best_title_wins(self):
        from app import library
        rows = [{"module_slug": "genitourinary", "subject": "Anatomy", "title": "The ovary",
                 "page_from": 10, "page_to": 14},
                {"module_slug": "genitourinary", "subject": "Histology",
                 "title": "Ovary and ovarian cycle", "page_from": 2, "page_to": 6},
                {"module_slug": "respiratory", "subject": "Anatomy", "title": "The pleura",
                 "page_from": 3, "page_to": 9}]

        class Fake(library.Books):
            def _rest(self, table, query):
                return rows

        books = Fake("https://x.supabase.co", "k", tempfile.mkdtemp())
        found = books.find("the ovary")
        self.assertEqual(found[0]["title"], "The ovary")
        self.assertTrue(all("pleura" not in row["title"] for row in found))

    def test_a_figure_comes_out_with_the_caption_under_it(self):
        from app import library
        sample = os.path.join("/downloads", "Adrenal gland - Pictures-f34ef148.pdf")
        if not os.path.exists(sample):
            self.skipTest("no sample book to read")
        out = tempfile.mkdtemp()
        figures = library.page_figures(sample, 1, 1, out, "Adrenal", 4)
        self.assertTrue(figures, "a page with figures must give figures")
        self.assertTrue(all(f["caption"] for f in figures), "every figure carries its caption")


class StructureTest(unittest.TestCase):
    """What he asked for: points, headings and tables, never a paragraph."""

    def test_a_paragraph_comes_back_as_short_points(self):
        from app import note_en
        log = []
        items = [("C", "T", "", "bullet", {
            "text": "The ovary lies on the lateral pelvic wall. It sits in the ovarian fossa. "
                    "It is almond shaped.",
            "quote": "q"})]
        out = note_en._tidy(items, log.append)
        self.assertEqual([o[4]["text"] for o in out],
                         ["The ovary lies on the lateral pelvic wall.",
                          "It sits in the ovarian fossa.", "It is almond shaped."])
        self.assertTrue(any("split into short points" in line for line in log))

    def test_a_table_keeps_four_columns_at_most(self):
        from app import note_en
        items = [("C", "T", "", "table", {
            "head": ["A", "B", "C", "D", "E"],
            "rows": [{"cells": ["1", "2", "3", "4", "5"], "quote": "q"},
                     {"cells": ["6", "7", "8", "9", "10"], "quote": "q"}]})]
        out = note_en._tidy(items, lambda *a: None)
        self.assertEqual(out[0][4]["head"], ["A", "B", "C", "D"])
        self.assertEqual(out[0][4]["rows"][0]["cells"], ["1", "2", "3", "4"])

    def test_the_prompt_asks_for_structure_and_forbids_paragraphs(self):
        from app import note_en
        self.assertIn("paragraph", note_en.SYSTEM_EN.lower())
        self.assertIn("chapter", note_en.SYSTEM_EN)
        self.assertIn("table", note_en.SYSTEM_EN.lower())
        self.assertIn("chapter", note_en.SYSTEM_AR)
        self.assertIn("جدول", note_en.SYSTEM_AR)


class RenderTest(unittest.TestCase):
    def test_the_note_pdf_holds_the_chapters_topics_boxes_and_the_table(self):
        import pymupdf
        from app import note_en
        from app.render_doc import note_pdf
        document, _ = note_en.build(TRANSCRIPT, FakeGroq(), pause=0, log=lambda *a: None)
        document.title = "Lecture Note — Anatomy"
        out = os.path.join(tempfile.mkdtemp(), "note.pdf")
        pages = note_pdf(document, out, ["34:10 min", "1,301 words", "images off"],
                         subtitle="مذكرة محاضرة", fonts=FONTS)
        self.assertGreaterEqual(pages, 1)
        text = "".join(pymupdf.open(out)[i].get_text()
                       for i in range(pymupdf.open(out).page_count))
        for wanted in ("The ovary", "Position", "IMPORTANT", "Structure", "Artery",
                       "34:10", "1,301"):
            self.assertIn(wanted, text)

    def test_the_verbatim_pdf_carries_times_and_her_words(self):
        import pymupdf
        from app.render_doc import verbatim_pdf
        out = os.path.join(tempfile.mkdtemp(), "v.pdf")
        verbatim_pdf(TRANSCRIPT, 2050, out, title="Lecture transcript",
                     subtitle="التفريغ الحرفي", chips=["34:10 min"], fonts=FONTS)
        doc = pymupdf.open(out)
        text = "".join(doc[i].get_text() for i in range(doc.page_count))
        self.assertRegex(text, r"\d\d:\d\d")
        self.assertIn("ovary", text)

    def test_the_questions_pdf_is_left_to_right(self):
        import pymupdf
        from app.render_doc import questions_pdf
        out = os.path.join(tempfile.mkdtemp(), "q.pdf")
        questions_pdf([("What does the broad ligament cover?",
                        "It covers the uterus, the fallopian tube and the ovary.")],
                      out, title="Important questions", chips=["34:10 min"], fonts=FONTS)
        doc = pymupdf.open(out)
        text = "".join(doc[i].get_text() for i in range(doc.page_count))
        self.assertIn("What does the broad ligament cover?", text)
        self.assertIn("IMPORTANT".lower() if False else "Important questions", text)

    def test_a_question_carries_her_words_and_short_points(self):
        import pymupdf
        from app.render_doc import questions_pdf
        out = os.path.join(tempfile.mkdtemp(), "q.pdf")
        questions_pdf([{"q": "What forms the posterior boundary of the ovarian fossa?",
                        "points": ["The **ureter**", "The **internal iliac artery**",
                                   "Lowered by no more than 10 mEq/L"],
                        "quote": "هلاقي ureter وهلاقي internal iliac artery"}],
                      out, title="Important questions", fonts=FONTS)
        doc = pymupdf.open(out)
        text = "".join(doc[i].get_text() for i in range(doc.page_count))
        self.assertIn("Important Exam Questions", text)      # the strip over the questions
        self.assertIn("Q1:", text)
        self.assertIn("Answer", text)
        self.assertIn("ureter", text)                        # a point, not a paragraph
        self.assertIn("كلام الدكتور", text)                   # her own words underneath
        self.assertIn("internal iliac artery", text)

    def test_the_verbatim_line_says_what_the_document_is(self):
        import pymupdf
        from app.render_doc import verbatim_pdf
        out = os.path.join(tempfile.mkdtemp(), "v.pdf")
        verbatim_pdf(TRANSCRIPT, 2050, out, title="Lecture transcript", fonts=FONTS,
                     meta=["تفريغ حرفي", "المدة 34:10", "1,301 كلمة"])
        doc = pymupdf.open(out)
        text = "".join(doc[i].get_text() for i in range(doc.page_count))
        # the Arabic line itself does not survive text extraction; the numbers on it do
        for wanted in ("34:10", "1,301"):
            self.assertIn(wanted, text)

    def test_the_frozen_template_is_still_the_frozen_template(self):
        """The look Mohamed approved on 1 January 2027: banner, footer, strip, her words."""
        import pymupdf
        from app.doc import Document
        from app.render_doc import note_pdf, questions_pdf, verbatim_pdf
        folder = tempfile.mkdtemp()
        document = Document(title="Lecture")
        document.add("Chapter one", "A topic",
                     {"kind": "bullet", "text": "The ovary sits in the fossa."})
        note = os.path.join(folder, "n.pdf")
        note_pdf(document, note, ["34:10 min"], fonts=FONTS)
        questions = os.path.join(folder, "q.pdf")
        questions_pdf([{"q": "Where does the ovary sit?", "points": ["In the **ovarian fossa**"],
                        "quote": "قاعد في ovarian fossa"}], questions, title="Q", fonts=FONTS)
        verbatim = os.path.join(folder, "v.pdf")
        verbatim_pdf(TRANSCRIPT, 2050, verbatim, title="V", fonts=FONTS,
                     meta=["تفريغ حرفي", "المدة 34:10", "1,301 كلمة"])
        for path, marks in ((note, ("M E D S I A", "01", "❖")),      # the footer is letterspaced
                            (questions, ("M E D S I A", "Important Exam Questions", "Q1:",
                                         "Answer")),
                            (verbatim, ("M E D S I A", "34:10", "1,301"))):
            doc = pymupdf.open(path)
            text = "".join(doc[i].get_text() for i in range(doc.page_count))
            for mark in marks:
                self.assertIn(mark, text, "%s lost %r" % (os.path.basename(path), mark))

    def test_the_health_door_answers_the_host(self):
        import urllib.request
        from app import health
        door = health.serve(port=0, status={"status": "ok"})
        self.assertIsNotNone(door)
        try:
            port = door.server_address[1]
            with urllib.request.urlopen("http://127.0.0.1:%d/health" % port, timeout=5) as answer:
                self.assertEqual(200, answer.status)
                self.assertIn("ok", answer.read().decode())
        finally:
            door.shutdown()
        self.assertIsNone(health.serve(status={}) if not os.environ.get("PORT") else None)

    def test_the_note_takes_its_pictures_from_the_book(self):
        """A figure goes under the topic, in a frame, with the book's caption underneath."""
        import pymupdf
        from app import figures, library
        from app.doc import Document
        from app.render_doc import note_pdf
        folder = tempfile.mkdtemp()

        # a "book" with one picture on its second page, captioned underneath
        png = os.path.join(folder, "plate.png")
        pix = pymupdf.Pixmap(pymupdf.csRGB, pymupdf.IRect(0, 0, 420, 320))
        pix.set_rect(pix.irect, (230, 240, 250))
        pix.set_rect(pymupdf.IRect(20, 20, 200, 160), (40, 110, 90))
        pix.set_rect(pymupdf.IRect(220, 40, 400, 300), (190, 60, 70))
        pix.save(png)
        book = os.path.join(folder, "book.pdf")
        doc = pymupdf.open()
        page = doc.new_page()
        page.insert_text((60, 60), "Chapter one")
        page = doc.new_page()
        page.insert_image(pymupdf.Rect(60, 80, 460, 400), filename=png)
        page.insert_text((60, 440), "The ovarian fossa from the lateral pelvic wall")
        doc.save(book)

        class StubBooks:
            ready = True

            def figures_for(self, topic, outdir, limit=3):
                return library.page_figures(book, 2, 2, outdir, "Clinical Anatomy", limit)

        document = Document(title="Lecture")
        document.add("The ovary", "Position", {"kind": "bullet", "text": "It sits in the fossa."})
        placed = figures.attach_books(document, StubBooks(), folder, per_topic=2)
        self.assertEqual(1, placed)
        self.assertEqual(1, len(document.chapters[0]["topics"][0]["images"]))

        out = os.path.join(folder, "note.pdf")
        note_pdf(document, out, ["34:10 min"], fonts=FONTS)
        page_text = "".join(pymupdf.open(out)[i].get_text()
                            for i in range(pymupdf.open(out).page_count))
        self.assertIn("ovarian fossa from the lateral pelvic wall", page_text)


if __name__ == "__main__":
    unittest.main(verbosity=2)
