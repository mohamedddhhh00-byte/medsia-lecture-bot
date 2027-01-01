# -*- coding: utf-8 -*-
"""A note that reads as one piece: her sentences, in her order, as paragraphs.

No sentence here is written by us. Sentences are chosen from the transcript, the chatter is
left out, and they are joined into paragraphs. Nothing is reworded.
"""
import re
from collections import OrderedDict

from .note import (GENERIC, MAX_STRESSED, STRONG_CUES, dominant, flat, latin_phrases,
                   sentences)

FILLERS = ("طيب", "بص", "خلاص", "يعني", "تمام", "اه", "أه", "ايه", "طب")
# a question to the class is not a note sentence
CLASS_QUESTION = ("شايفين", "فاهمين", "تمام؟", "مش كده", "كام واحد", "عايزين", "مش فاهمه",
                  "في مشكلة", "واضح؟", "ماشي؟", "سمعتوني", "ايوه؟", "صح؟")
MIN_WORDS = 5
PARAGRAPH_WORDS = 62
MAX_PARAGRAPH_SENTENCES = 4
MIN_RUN = 3
MAX_SECTIONS = 6


class Note:
    def __init__(self, title="", sections=None, stressed=None, unclear=None):
        self.title = title
        self.sections = sections or []
        self.stressed = stressed or []
        self.unclear = unclear or []

    @property
    def is_empty(self):
        return not any(s.get("paragraphs") for s in self.sections)

    @property
    def paragraphs(self):
        return sum(len(s["paragraphs"]) for s in self.sections)


def clean(sentence):
    """Drop the chatter at the front of a sentence and fix its end. No words are added."""
    text = flat(sentence)
    changed = True
    while changed:
        changed = False
        for filler in FILLERS:
            if text.startswith(filler + " ") or text.startswith(filler + "، "):
                text = text[len(filler):].lstrip(" ،")
                changed = True
    text = text.strip(" ،")
    if text and text[-1] not in ".؟!":
        text += "."
    return text


LATIN_WORD = re.compile(r"[A-Za-z]{3,}")


def _informative(text):
    """Keep a sentence when it carries a term or a full thought; drop the chatter."""
    if LATIN_WORD.search(text):
        return True
    return len(text.split()) >= 14


def _usable(sentence):
    text = clean(sentence)
    if len(text.split()) < MIN_WORDS:
        return None
    if text.endswith("؟") and (len(text.split()) < 12 or any(q in text for q in CLASS_QUESTION)):
        return None
    return text if _informative(text) else None


def _dedupe(items):
    """Her repeated sentences appear once."""
    kept, seen = [], []
    for sentence in items:
        words = set(re.findall(r"\w+", sentence.lower()))
        if any(len(words & other) / max(1, len(words | other)) > 0.75 for other in seen):
            continue
        seen.append(words)
        kept.append(sentence)
    return kept


def _paragraphs(group):
    out, current, words = [], [], 0
    for sentence in group:
        current.append(sentence)
        words += len(sentence.split())
        if words >= PARAGRAPH_WORDS or len(current) >= MAX_PARAGRAPH_SENTENCES:
            out.append(" ".join(current))
            current, words = [], 0
    if current:
        if out and len(" ".join(current).split()) < 18:
            out[-1] = out[-1] + " " + " ".join(current)
        else:
            out.append(" ".join(current))
    return out


def build(text, title="", max_sections=MAX_SECTIONS, unclear=None):
    sents = _dedupe([s for s in (_usable(x) for x in sentences(text)) if s])
    if not sents:
        return Note(title=title, unclear=unclear or ["التسجيل مفيهوش كلام كافي يتعمل منه مذكرة."])
    WEAK = GENERIC | {"female", "male", "side", "sides", "angle", "inch", "inches", "shape",
                      "level", "same", "sorry", "good", "type", "types"}
    anchors = [a for a in latin_phrases(text)
               if not all(word in WEAK for word in a.split())][:10]

    runs = []
    for sentence in sents:
        dom = dominant(sentence, anchors) if anchors else None
        if runs and (dom is None or dom == runs[-1][0]):
            runs[-1][1].append(sentence)
        else:
            runs.append([dom, [sentence]])
    # she opens the lecture by naming what it covers: keep that as an opening paragraph
    opening = []
    if runs and runs[0][0] is None and len(runs[0][1]) >= 2:
        opening = runs.pop(0)[1]

    merged = []
    for dom, group in runs:
        if merged and len(group) < MIN_RUN:
            merged[-1][1].extend(group)
        else:
            merged.append([dom, list(group)])

    by_topic = OrderedDict()
    for dom, group in merged:
        by_topic.setdefault(dom, []).extend(group)
    while len(by_topic) > max_sections:
        smallest = min(by_topic.items(), key=lambda kv: len(kv[1]))
        keys = list(by_topic)
        idx = keys.index(smallest[0])
        neighbour = keys[idx - 1] if idx > 0 else keys[1]
        by_topic[neighbour].extend(by_topic.pop(smallest[0]))

    # a section with one or two paragraphs is a detour, not a topic
    small = [(k, g) for k, g in by_topic.items() if len(_paragraphs(g)) < 3]
    for key, group in small:
        if len(by_topic) <= 3:
            break
        keys = list(by_topic)
        idx = keys.index(key)
        neighbour = keys[idx - 1] if idx > 0 else keys[idx + 1]
        by_topic[neighbour] = by_topic[neighbour] + group
        del by_topic[key]

    sections = []
    if opening:
        sections.append({"term": "المقدمة", "label": "", "paragraphs": _paragraphs(opening)})
    for dom, group in by_topic.items():
        paragraphs = _paragraphs(group)
        if paragraphs:
            term = (dom or "").strip()
            term = term[:1].upper() + term[1:] if term else ""
            sections.append({"term": term,
                             "label": "" if dom else "المحاضرة",
                             "paragraphs": paragraphs})

    # emphasis is its own signal: look at every sentence, not only the informative ones
    candidates = [clean(x) for x in sentences(text)]
    candidates = [x for x in candidates if len(x.split()) >= 7]
    stressed, chosen = [], []
    for sentence in candidates:
        low = sentence.lower()
        if not any(cue in low for cue in STRONG_CUES):
            continue
        words = set(re.findall(r"\w+", sentence.lower()))
        if any(len(words & other) / max(1, len(words | other)) > 0.6 for other in chosen):
            continue
        chosen.append(words)
        stressed.append({"topic": (dominant(sentence, anchors) or "").strip(),
                         "quote": sentence})
        if len(stressed) >= MAX_STRESSED:
            break

    return Note(title=title, sections=sections, stressed=stressed, unclear=unclear or [])


def title_from(terms):
    """'الـ ovary والـ uterus' style, from words already in the lecture."""
    terms = [t for t in terms if t]
    if not terms:
        return "مذكرة محاضرة"
    if len(terms) == 1:
        return "الـ " + terms[0]
    return " والـ ".join(["الـ " + terms[0]] + terms[1:])


SYSTEM = ("أنت بتنظم مذكرة من تفريغ محاضرة طب بالعامية المصرية مع مصطلحات إنجليزي. "
          "شغلك تنظيم مش تأليف: بتختار جمل الدكتور زي ما هي وترتبها في فقرات. "
          "ممنوع تكتب أي جملة من عندك، وممنوع تغيّر كلمة في جملة.")

INSTRUCTIONS = """عندك جزء من تفريغ المحاضرة. رجّع JSON بس:
{{"sections":[{{"term":"<المصطلح الإنجليزي زي ما هو في النص>",
               "label":"<لابل قصير بالعامية، ٢-٤ كلمات>",
               "paragraphs":[["<جملة منقولة حرفياً>","<جملة منقولة حرفياً>"]]}}],
  "stressed":[{{"topic":"<المصطلح>","quote":"<جملة الدكتور حرفياً>"}}]}}

قواعد:
1. كل جملة في paragraphs منقولة حرفياً من النص، نفس الكلمات ونفس الترتيب.
2. كل فقرة ٢-٤ جمل مترابطة، بترتيب المحاضرة.
3. سيب الكلام اللي مش مفيد (الأسئلة على الفصل، التكرار، "طيب" و"تمام").
4. الأقسام بترتيب المحاضرة، من غير تكرار.
5. stressed: الجمل اللي أكدت عليها (مهم، خد بالك، احفظ، في الامتحان، هنسأل).

النص:
{chunk}
"""

_SQUASH = re.compile(r"[^\w\u0621-\u064A]+")


def squash(text):
    """Compare sentences by their words, not their punctuation or diacritics."""
    return _SQUASH.sub(" ", flat(text)).strip().lower()


def _chunks(text, chunk_tokens=2000):
    from .note import _chunks as note_chunks
    return note_chunks(text, chunk_tokens)


def _parse(content):
    import json
    content = re.sub(r"^```(?:json)?|```$", "", (content or "").strip(), flags=re.M).strip()
    try:
        return json.loads(content)
    except ValueError:
        i, j = content.find("{"), content.rfind("}")
        if i >= 0 and j > i:
            return json.loads(content[i:j + 1])
        raise


def build_from_model(text, groq, pause=30, log=None):
    """The model groups her sentences into paragraphs. Anything it wrote itself is dropped."""
    import time
    log = log or (lambda *a, **k: None)
    whole = squash(text)
    sections, stressed, used = [], [], set()
    for chunk in _chunks(text):
        payload = _parse(groq.chat_json(SYSTEM, INSTRUCTIONS.format(chunk=chunk)))
        for raw in payload.get("sections") or []:
            paragraphs = []
            for group in raw.get("paragraphs") or []:
                if isinstance(group, str):
                    group = [group]
                good = []
                for sentence in group:
                    sentence = flat(sentence)
                    key = squash(sentence)
                    if len(key.split()) < 4 or key not in whole:
                        if sentence:
                            log("dropped a sentence the model wrote itself")
                        continue
                    if key in used:
                        continue
                    used.add(key)
                    if sentence[-1] not in ".؟!":
                        sentence += "."      # punctuation only, no words added
                    good.append(sentence)
                if len(good) >= 2:
                    paragraphs.append(" ".join(good))
            if paragraphs:
                sections.append({"term": flat(raw.get("term")), "label": flat(raw.get("label")),
                                 "paragraphs": paragraphs})
        for raw in payload.get("stressed") or []:
            quote = flat(raw.get("quote"))
            if quote and squash(quote) in whole:
                stressed.append({"topic": flat(raw.get("topic")), "quote": quote})
        if pause:
            time.sleep(pause)
    if not sections:
        return None
    seen, unique = set(), []
    for point in stressed:
        key = squash(point["quote"])
        if key in seen:
            continue
        seen.add(key)
        unique.append(point)
    return Note(sections=sections[:MAX_SECTIONS], stressed=unique[:MAX_STRESSED])
