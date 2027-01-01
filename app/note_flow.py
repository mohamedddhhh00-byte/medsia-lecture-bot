# -*- coding: utf-8 -*-
"""The organised note in Flow's language: English headings, her sentences as the content.

Nothing here is written by us. Section titles and subheadings are the terms she says; every
bullet, IMPORTANT and MCQ line is one of her sentences, unchanged.
"""
import os
import re
from collections import OrderedDict

from .note import GENERIC, flat, latin_phrases, sentences
from .note2 import CLASS_QUESTION, FILLERS, clean

WEAK = GENERIC | {"female", "male", "side", "sides", "angle", "inch", "inches", "shape",
                  "level", "same", "sorry", "good", "type", "types", "part", "parts"}
IMPORTANT_CUES = ("مهم", "خد بالك", "خلي بالك", "احفظ", "خد قاعدة", "أكد", "اكد", "ركز")
MCQ_CUES = ("في الامتحان", "هنسأل", "هنسال", "الامتحان", "هيسأل")
MIN_WORDS = 5
MAX_SECTIONS = 7
MAX_BULLET = 240


class Note:
    def __init__(self, title="", sections=None, stressed=None, unclear=None):
        self.title = title
        self.sections = sections or []
        self.stressed = stressed or []
        self.unclear = unclear or []

    @property
    def is_empty(self):
        return not any(s["blocks"] for s in self.sections)

    @property
    def boxes(self):
        return sum(1 for s in self.sections for b in s["blocks"]
                   if b["kind"] != "bullet")


def _kind(sentence):
    low = sentence.lower()
    if any(cue in low for cue in MCQ_CUES):
        return "mcq"
    if any(cue in low for cue in IMPORTANT_CUES):
        return "important"
    return "bullet"


def _usable(sentence):
    text = clean(sentence)
    if len(text.split()) < MIN_WORDS:
        return None
    if text.endswith("؟") and (len(text.split()) < 12 or any(q in text for q in CLASS_QUESTION)):
        return None
    if not re.search(r"[A-Za-z]{3,}", text) and len(text.split()) < 14:
        return None
    return text


def _dedupe(items):
    kept, seen = [], []
    for sentence in items:
        words = set(re.findall(r"\w+", sentence.lower()))
        if any(len(words & other) / max(1, len(words | other)) > 0.75 for other in seen):
            continue
        seen.append(words)
        kept.append(sentence)
    return kept


def _title_case(term):
    return " ".join(w[:1].upper() + w[1:] for w in term.split())


def build(text, title=""):
    sents = _dedupe([s for s in (_usable(x) for x in sentences(text)) if s])
    if not sents:
        return Note(title=title, unclear=["التسجيل مفيهوش كلام كافي يتعمل منه مذكرة."])
    anchors = [a for a in latin_phrases(text) if not all(w in WEAK for w in a.split())]

    # top level: the terms she keeps coming back to
    top = anchors[:MAX_SECTIONS] or []
    runs = []
    for sentence in sents:
        low = sentence.lower()
        hit = next((a for a in top if re.search(r"(?<![A-Za-z])" + re.escape(a) + r"s?(?![A-Za-z])", low)), None)
        if runs and (hit is None or hit == runs[-1][0]):
            runs[-1][1].append(sentence)
        else:
            runs.append([hit, [sentence]])
    by_top = OrderedDict()
    for dom, group in runs:
        by_top.setdefault(dom, []).extend(group)

    sections = []
    for dom, group in by_top.items():
        if len(group) < 3 and sections:
            sections[-1]["raw"].extend(group)
            continue
        sections.append({"term": dom, "raw": list(group)})
    if not sections:
        sections = [{"term": None, "raw": sents}]

    out = []
    for index, sec in enumerate(sections[:MAX_SECTIONS], start=1):
        taken = {s["term"] for s in sections if s["term"]}
        sub_anchors = [a for a in anchors if a not in taken
                       and any(a in s.lower() for s in sec["raw"])][:12]
        blocks, current = [], None
        for sentence in sec["raw"]:
            low = sentence.lower()
            sub = next((a for a in sub_anchors
                        if re.search(r"(?<![A-Za-z])" + re.escape(a) + r"s?(?![A-Za-z])", low)), None)
            if sub and sub != current and current is not None:
                current = sub
                blocks.append({"kind": "sub", "text": _title_case(sub)})
            elif sub and current is None:
                current = sub
                blocks.append({"kind": "sub", "text": _title_case(sub)})
            blocks.append({"kind": _kind(sentence), "text": sentence[:MAX_BULLET]})
        # a two-word fragment is not a bullet: it belongs to the one before it
        merged = []
        for block in blocks:
            if (block["kind"] == "bullet" and merged and merged[-1]["kind"] == "bullet"
                    and len(block["text"].split()) < 6):
                merged[-1]["text"] = merged[-1]["text"].rstrip(". ") + ". " + block["text"]
                continue
            merged.append(block)
        blocks = merged

        # a wall of red boxes helps nobody: keep the strongest few in each section
        keep = {"important": 2, "mcq": 1}
        seen = {"important": 0, "mcq": 0}
        for block in blocks:
            if block["kind"] in keep:
                if seen[block["kind"]] >= keep[block["kind"]]:
                    block["kind"] = "bullet"
                else:
                    seen[block["kind"]] += 1
        if not any(b["kind"] != "sub" for b in blocks):
            continue
        out.append({"n": "%02d" % index,
                    "term": _title_case(sec["term"]) if sec["term"] else "Introduction",
                    "blocks": blocks})
    stressed = [{"topic": s["term"], "quote": b["text"], "kind": b["kind"]}
                for s in out for b in s["blocks"] if b["kind"] in ("important", "mcq")]
    return Note(title=title, sections=out, stressed=stressed)


def attach_images(note, deck_path, outdir):
    """Put the deck's own figures under the sections they belong to. No deck, no pictures."""
    from . import slides
    os.makedirs(outdir, exist_ok=True)
    items = slides.figures(slides.load(deck_path))
    chosen = slides.assign(items, note.sections)
    for pick in chosen:
        path = os.path.join(outdir, "fig-%s-%s.png" % (pick["section"] + 1, pick["slide"]))
        with open(path, "wb") as handle:
            handle.write(pick["data"])
        note.sections[pick["section"]].setdefault("images", []).append(
            {"path": path, "slide": pick["slide"]})
    return len(chosen)


def build_from_model(text, groq, pause=30, log=None):
    """The model groups her sentences; the paragraph builder already checks every one of them."""
    from .note2 import build_from_model as paragraphs
    base = paragraphs(text, groq, pause=pause, log=log)
    if base is None:
        return None
    sections = []
    for sec in base.sections:
        blocks = []
        for paragraph in sec["paragraphs"]:
            for sentence in re.split(r"(?<=[.؟!])\s+", paragraph):
                if len(sentence.split()) < 4:
                    continue
                blocks.append({"kind": _kind(sentence), "text": sentence})
        if blocks:
            sections.append({"n": "%02d" % (len(sections) + 1),
                             "term": _title_case(sec["term"]) or "Introduction",
                             "blocks": blocks})
    if not sections:
        return None
    stressed = [{"topic": s["term"], "quote": b["text"], "kind": b["kind"]}
                for s in sections for b in s["blocks"] if b["kind"] in ("important", "mcq")]
    return Note(sections=sections, stressed=stressed)


CUE_QUESTION = (
    ("هنسأل", "هنسأل على إيه؟"),
    ("هنسال", "هنسأل على إيه؟"),
    ("في الامتحان", "إيه اللي هيجي في الامتحان؟"),
    ("الامتحان", "إيه اللي هيجي في الامتحان؟"),
    ("احفظ", "إيه اللي لازم تحفظه؟"),
    ("خد قاعدة", "إيه القاعدة اللي قالها؟"),
    ("خد بالك", "خد بالك من إيه؟"),
    ("خلي بالك", "خلي بالك من إيه؟"),
    ("ركز", "إيه اللي ركزت عليه؟"),
    ("أكد", "إيه اللي أكدت عليه؟"),
    ("اكد", "إيه اللي أكدت عليه؟"),
    ("مهم", "إيه اللي مهم هنا؟"),
)


def question_for(point):
    """A prompt built from her own cue and the topic she was on. It adds no content."""
    quote = (point.get("quote") or "").lower()
    topic = (point.get("topic") or "").strip()
    question = "إيه اللي شدّدت عليه هنا؟"
    for cue, text in CUE_QUESTION:
        if cue in quote:
            question = text
            break
    if topic and topic != "Introduction":
        question = question[:-1] + " في الـ %s؟" % topic
    return question


def questions(note):
    return [(question_for(point), point["quote"]) for point in note.stressed]
