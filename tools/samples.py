# -*- coding: utf-8 -*-
"""The two samples for the parent: the verbatim transcript and the exam questions.

Run from the repository root: python3 tools/samples.py [transcript] [duration-seconds]
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from app import render_doc as R                              # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TEXT = open(sys.argv[1] if len(sys.argv) > 1 else "/tmp/transcript.txt", encoding="utf-8").read()
DURATION = int(sys.argv[2]) if len(sys.argv) > 2 else 34 * 60 + 10
WORDS = len(TEXT.split())
TITLE = "Anatomy — The ovary and the uterus"
FONTS = {k: os.path.join(ROOT, "assets", v) for k, v in {
    "inter": "Inter.woff2", "serif": "SourceSerif4.woff2",
    "naskh": "NotoNaskhArabic.woff2", "naskh_bold": "NotoNaskhArabic-Bold.ttf"}.items()}
LOGO = os.path.join(ROOT, "assets", "medsia-logo.png")


def said(start, stops=2):
    """Her own words, taken from the transcript at a marker, up to a number of full stops."""
    at = TEXT.find(start)
    if at < 0:
        raise SystemExit("marker not in transcript: %s" % start)
    out = ""
    for _ in range(stops):
        end = TEXT.find(".", at)
        end = len(TEXT) if end < 0 else end
        out += TEXT[at:end + 1]
        at = end + 1
    return " ".join(out.split())


def mmss(seconds):
    return "%d:%02d" % (seconds // 60, seconds % 60)


def verbatim(out="/downloads/medsia_verbatim_final.pdf"):
    return R.verbatim_pdf(TEXT, DURATION, out, title=TITLE,
                          subtitle="التفريغ الحرفي، بكلام الدكتور زي ما اتقال",
                          fonts=FONTS, logo=LOGO,
                          meta=["تفريغ حرفي", "المدة %s" % mmss(DURATION),
                                "%s كلمة" % "{:,}".format(WORDS)])


ITEMS = [
    {"q": "How many ovaries are there, and where does each one sit?",
     "points": ["**Two** ovaries, one on each side",
                "Each sits in the **lateral pelvic wall**",
                "Lying in a depression called the **ovarian fossa**"],
     "quote": said("عندي two ovaries")},
    {"q": "What is the shape and the size of the ovary?",
     "points": ["Shaped like an **almond**",
                "Measures **3 × 2 × 1 cm**",
                "The uterus is measured in **inches**, the ovary in centimetres"],
     "quote": said("عندي الـ ovary بيبقى شكله")},
    {"q": "What forms the posterior boundary of the ovarian fossa?",
     "points": ["The **ureter**", "The **internal iliac artery**",
                "A boundary she said must be written down"],
     "quote": said("طيب posterior هلاقي مين")},
    {"q": "What passes lateral to the ovarian fossa?",
     "points": ["The **obturator nerve**", "The **vessels** of the lateral wall"],
     "quote": said("طيب بص بقى في الـ fossa دي مين معدي")},
    {"q": "What does the broad ligament cover?",
     "points": ["It covers the **uterus** and everything related to it",
                "Under it lie the **fallopian tube**, the **ovary** and the **ovarian ligament**",
                "The part between the ovary and the ligament is the **mesovarium**"],
     "quote": said("ligament كبير غطى الـ uterus")},
    {"q": "What does the ovarian ligament join?",
     "points": ["The **lower end** of the ovary",
                "To the **lateral aspect** of the uterus",
                "It is a ligament on its own, not part of another one"],
     "quote": said("الـ lower end دي متصلة بالـ uterus")},
    {"q": "What is the mesovarium?",
     "points": ["The **peritoneal fold** between the ovary and the broad ligament",
                "A **part of the broad ligament**",
                "It carries the vessels to the ovary"],
     "quote": said("igament في external هنا مفروض يجي بنسميه mesovarium")},
    {"q": "Where does the suspensory ligament of the ovary attach?",
     "points": ["At the **upper end** of the ovary",
                "It carries the **ovarian vessels**",
                "It reaches the **lateral side** of the pelvis"],
     "quote": said("upper end suspensory ligament of ovary")},
    {"q": "What covers the medial surface of the ovary?",
     "points": ["The **fimbria** of the **infundibulum**",
                "The tube and the fimbria come onto the ovary",
                "The rest of the surface is free"],
     "quote": said("medial surface أو partially covered by مين")},
    {"q": "Where does the ovarian artery come from?",
     "points": ["From the **abdominal aorta**",
                "The **right** and the **left** each from its own side",
                "In the male the same artery is the **testicular artery**"],
     "quote": said("ligament هقول الـ arteries عندنا")},
    {"q": "How does the venous drainage of the ovary run?",
     "points": ["Through the **pampiniform plexus**",
                "The **right** ovarian vein to the **IVC**",
                "The **left** ovarian vein to the **left renal vein**"],
     "quote": said("الـ venous drainage مهم")},
    {"q": "What is the rule for the lymphatic drainage of a pelvic organ?",
     "points": ["It follows the **arteries**",
                "So learn the **arterial supply** first",
                "The nodes lie along the same route"],
     "quote": said("عشان لما أجي أسألك عن الـ lymphatic drainage")},
]


def questions(out="/downloads/medsia_questions_final.pdf"):
    return R.questions_pdf(ITEMS, out, title=TITLE,
                           subtitle="What she stressed in the lecture",
                           fonts=FONTS, logo=LOGO)


if __name__ == "__main__":
    print("verbatim pages:", verbatim())
    print("questions pages:", questions())
    import pymupdf
    for name, tag in (("medsia_verbatim_final.pdf", "v"), ("medsia_questions_final.pdf", "q")):
        doc = pymupdf.open("/downloads/" + name)
        for i in range(min(2, doc.page_count)):
            doc[i].get_pixmap(dpi=110).save("/downloads/new-%s%d.png" % (tag, i + 1))
        print(name, doc.page_count, "pages")
