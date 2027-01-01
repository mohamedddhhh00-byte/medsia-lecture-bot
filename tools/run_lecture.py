# -*- coding: utf-8 -*-
"""The three documents for one lecture, from a transcript that already exists.

This is the path the bot takes, without Telegram: the note, the questions and the verbatim
transcript, written by the model from her words and checked against them.

    GROQ_API_KEY=... python3 tools/run_lecture.py --transcript /tmp/transcript.txt \
        --duration 2050 --title "Anatomy — The ovary and the uterus" --out /downloads

Without a key, `--stub` runs the same pipeline on canned model answers, which proves the
plumbing and nothing about the writing.
"""
import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from app import note_en, note_flow, render_doc                # noqa: E402
from app.groq import Groq                                      # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FONTS = {k: os.path.join(ROOT, "assets", v) for k, v in {
    "inter": "Inter.woff2", "serif": "SourceSerif4.woff2",
    "naskh": "NotoNaskhArabic.woff2", "naskh_bold": "NotoNaskhArabic-Bold.ttf"}.items()}
LOGO = os.path.join(ROOT, "assets", "medsia-logo.png")


def mmss(seconds):
    return "%d:%02d" % (seconds // 60, seconds % 60)


def run(text, duration, title, out, groq, pause=0, log=print):
    words = len(text.split())
    chips = ["%s min" % mmss(duration), "%s words" % "{:,}".format(words)]
    made = []

    document, dropped = note_en.build(text, groq, pause=pause, log=log, lang="en")
    if document is None or document.is_empty:
        log("the note came back empty")
    else:
        document.title = title
        path = os.path.join(out, "lecture_note.pdf")
        pages = render_doc.note_pdf(document, path, chips, subtitle="Lecture note",
                                    fonts=FONTS, logo=LOGO)
        log("note: %d pages, %d blocks dropped as unsupported" % (pages, len(dropped)))
        made.append(path)

    items = note_en.build_questions(text, groq, pause=pause, log=log, lang="en")
    if not items:
        log("the questions came back empty")
    else:
        path = os.path.join(out, "lecture_questions.pdf")
        pages = render_doc.questions_pdf(items, path, title=title,
                                         subtitle="What she stressed in the lecture",
                                         fonts=FONTS, logo=LOGO)
        log("questions: %d pages, %d questions" % (pages, len(items)))
        made.append(path)

    path = os.path.join(out, "lecture_verbatim.pdf")
    pages = render_doc.verbatim_pdf(
        text, duration, path, title=title,
        subtitle="التفريغ الحرفي، بكلام الدكتور زي ما اتقال", fonts=FONTS, logo=LOGO,
        meta=["تفريغ حرفي", "المدة %s" % mmss(duration), "%s كلمة" % "{:,}".format(words)])
    log("verbatim: %d pages" % pages)
    made.append(path)
    return made


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--transcript", required=True)
    parser.add_argument("--duration", type=int, required=True, help="seconds")
    parser.add_argument("--title", required=True)
    parser.add_argument("--out", default="/downloads")
    parser.add_argument("--pause", type=int, default=0)
    parser.add_argument("--stub", action="store_true", help="canned answers, no key needed")
    args = parser.parse_args()

    text = open(args.transcript, encoding="utf-8").read()
    if args.stub:
        sys.path.insert(0, os.path.join(ROOT, "tests"))
        from test_bot import FakeGroq
        groq = FakeGroq()
    else:
        key = os.environ.get("GROQ_API_KEY", "").strip()
        if not key:
            raise SystemExit("GROQ_API_KEY is not set; use --stub to check the plumbing")
        groq = Groq(key)
    for path in run(text, args.duration, args.title, args.out, groq, pause=args.pause):
        print(path)


if __name__ == "__main__":
    main()
