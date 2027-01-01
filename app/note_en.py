# -*- coding: utf-8 -*-
"""The medical note: written by the model, checked against her words, shaped as a document.

The model returns a flat list of blocks. Each block names its chapter, its topic and (when it has
one) its sub-topic, so the PDF can draw فصل ← موضوع ← موضوع فرعي. Every block carries a quote
from the transcript; a block whose quote is not in the transcript, or whose own terms are not in
that quote, is dropped and counted. Tables are checked row by row.

Nothing here writes clinical content itself. If the model gives nothing usable the caller falls
back to her own sentences, never to invented text.
"""
import json
import re
import time

from . import verify
from .doc import Document
from .note import sentences

SYSTEM_EN = (
    "You write a study note in English for a medical student, from a transcript of an Egyptian "
    "lecturer speaking Egyptian Arabic. This is a medical document, not prose. Rules, all of them "
    "strict:\n"
    "STRUCTURE (this matters most)\n"
    "0. Cover the whole lecture: every chapter, every topic and every sub-topic she spoke about, "
    "in order, from the first minute to the last. A lecture of forty minutes usually needs "
    "40 to 70 blocks. A short note that stops early is a failed note.\n"
    "1. Never write paragraphs. A block is one short point: 6 to 18 words, one idea, no full stop "
    "needed at the end. If an idea needs two sentences, it is two blocks.\n"
    "2. Organise with the hierarchy: chapter (a big division of the lecture), topic (a subject "
    "inside it), sub (a sub-topic inside the topic, short and noun-like: 'Boundaries', "
    "'Arterial supply', 'Relations'). Every block names its chapter, topic and, when it has one, "
    "its sub.\n"
    "3. Use sub headings generously: when the lecturer moves to a new aspect, open a sub.\n"
    "4. Whenever she compares two or more things side by side, or classifies a group, use a "
    "table: head with 2 to 4 short column titles, then rows. At least two rows. A table is never "
    "one row, and never a sentence.\n"
    "5. Mark what she stressed: kind 'important' for anything she flagged as important, and kind "
    "'mcq' for a point she framed as exam material.\n"
    "CONTENT\n"
    "6. Write every point in English, with the medical term in Latin script exactly as she said "
    "it (ovary, broad ligament, ampulla, internal iliac artery). The term goes in the point; do "
    "not explain it, do not add synonyms.\n"
    "7. Never add a fact, a number, a relation, or an example she did not say. If she did not say "
    "it, it is not in the note.\n"
    "8. Follow her order of the lecture.\n"
    "QUOTE\n"
    "9. Every block carries a quote: the exact Arabic words from the transcript that say it. Copy "
    "it character for character. Do not translate it, do not tidy it, do not shorten it below the "
    "words that carry the claim.\n"
    "Answer with JSON only."
)

SYSTEM_AR = (
    "أنت بتكتب مذكرة مراجعة لطالب طب من تفريغ محاضرة لدكتور بيتكلم مصري. دي وثيقة طبية منظمة، "
    "مش كلام متراكم. القواعد كلها إلزامية:\n"
    "التنظيم (الأهم)\n"
    "1. ممنوع باراجرافات. البلوك نقطة واحدة قصيرة: من 6 لـ18 كلمة، فكرة واحدة. لو الفكرة محتاجة "
    "جملتين، يبقوا بلوكين.\n"
    "2. رتّب بالهرمية: chapter (فصل) ثم topic (موضوع) ثم sub (موضوع فرعي قصير اسمي: «الحدود»، "
    "«التغذية الشريانية»، «العلاقات»). كل بلوك بيحدد الفصل والموضوع، والـsub لو ليه.\n"
    "3. استخدم الـsub كتير: أول ما الدكتور ينتقل لجانب جديد، افتح sub.\n"
    "4. لما يقارن حاجتين أو أكتر جنب بعض، أو يصنّف مجموعة، اعمل جدول: head بعناوين أعمدة قصيرة "
    "(2 لـ4)، وبعدها rows. صفين على الأقل. ممنوع جدول بصف واحد أو بجملة.\n"
    "5. علّم اللي شدّد عليه: kind = important لأي حاجة قال إنها مهمة، و kind = mcq لأي نقطة قال "
    "إنها بتيجي في الامتحان.\n"
    "المحتوى\n"
    "6. اكتب بالمصري زي ما قال، من غير إعادة صياغة. المصطلح الطبي باللاتيني زي ما هو "
    "(ovary, broad ligament).\n"
    "7. ممنوع تضيف معلومة أو رقم أو علاقة أو مثال مش موجود في التفريغ.\n"
    "8. امشي على ترتيب المحاضرة.\n"
    "الاقتباس\n"
    "9. كل بلوك معاه quote: كلام الدكتور الحرفي اللي بيقول الحاجة دي، منقول حرفيًا من التفريغ.\n"
    "رد بـ JSON بس."
)

SCHEMA = (
    '{"blocks": [{"chapter": "chapter title", "topic": "topic title", "sub": "sub-topic or empty", '
    '"kind": "bullet", "text": "one sentence", "quote": "exact words from the transcript"}, '
    '{"chapter": "...", "topic": "...", "kind": "table", "head": ["A", "B"], '
    '"rows": [{"cells": ["x", "y"], "quote": "exact words"}]}]}'
)

ASK = (
    "Transcript, sentences numbered. Use only these words as your source.\n\n%s\n\n"
    "Write the note for this part of the lecture as JSON in exactly this shape: %s"
)

ASK_QUESTIONS_EN = (
    "Transcript, sentences numbered.\n\n%s\n\n"
    "She marked some points as important or as exam material. Write the questions an examiner "
    "would ask on those points, in English. Answer each question in 2 to 4 short points of 4 to "
    "14 words each, never a paragraph; put a ** ** around the one term or number that carries the "
    "point. Then give the exact Arabic words from the transcript that support the answer. "
    "At most 10. JSON only, in this shape: "
    '{"questions": [{"question": "...", "points": ["...", "..."], "quote": "..."}]}'
)

ASK_QUESTIONS_AR = (
    "التفريغ، جمل مرقّمة.\n\n%s\n\n"
    "الدكتور شدّد على نقط معينة أو قال إنها مهمة أو بتيجي في الامتحان. اكتب الأسئلة اللي ممكن "
    "تيجي على النقط دي، بالمصري، وكل إجابة تبقى من 2 لـ 4 نقط قصيرة (4 لـ 14 كلمة للنقطة)، مش "
    "باراجراف، وحط ** ** حوالين المصطلح أو الرقم المهم. ومعاها الاقتباس الحرفي من التفريغ اللي "
    "بيسند الإجابة. 10 أسئلة كتير. رد بـ JSON بس، بالشكل ده: "
    '{"questions": [{"question": "...", "points": ["...", "..."], "quote": "..."}]}'
)

MAX_QUESTIONS = 10
MAX_CHAPTERS = 20
MAX_WORDS = 30          # a block longer than this is a paragraph, not a point
MAX_COLUMNS = 4


def _split(text):
    """A block that came back as a paragraph becomes short points, in her order.

    No words are added or changed: the text is only cut where she paused.
    """
    parts = [part.strip() for part in re.split(r"(?<=[.;:؟])\s+", text) if part.strip()]
    return parts or [text]


def _tidy(items, log):
    """Enforce the shape the student asked for: short points, tables with real columns."""
    out, split = [], 0
    for chapter, topic, sub, kind, payload in items:
        if kind == "table":
            head = payload["head"][:MAX_COLUMNS]
            rows = [{"cells": row["cells"][:MAX_COLUMNS], "quote": row["quote"]}
                    for row in payload["rows"]]
            out.append((chapter, topic, sub, kind, {"head": head, "rows": rows}))
            continue
        if kind == "sub":
            out.append((chapter, topic, sub, kind, payload))
            continue
        parts = _split(payload["text"])
        if len(parts) > 1:
            split += 1
        for part in parts:
            if len(part.split()) > MAX_WORDS:
                log("note: a block is %d words, longer than %d: %s"
                    % (len(part.split()), MAX_WORDS, part[:90]))
            out.append((chapter, topic, sub, kind, {"text": part, "quote": payload["quote"]}))
    if split:
        log("note: %d paragraph(s) split into short points" % split)
    return out


def _chunks(text, size):
    """Her sentences in order, in pieces small enough for one model call."""
    out, current = [], []
    for line in sentences(text):
        current.append(line)
        if len(current) >= size:
            out.append(" ".join(current))
            current = []
    if current:
        out.append(" ".join(current))
    return out


def _numbered(chunk):
    return "\n".join("%d. %s" % (i + 1, s) for i, s in enumerate(sentences(chunk)))


def _parse(raw, key):
    """The model's JSON, or None when it did not answer in the shape we asked for."""
    if not raw:
        return None
    text = raw.strip()
    if text.startswith("```"):
        text = re.sub(r"^```[a-z]*\n?|```$", "", text).strip()
    try:
        data = json.loads(text)
    except ValueError:
        start, end = text.find("{"), text.rfind("}")
        if start < 0 or end <= start:
            return None
        try:
            data = json.loads(text[start:end + 1])
        except ValueError:
            return None
    if not isinstance(data, dict):
        return None
    items = data.get(key)
    return items if isinstance(items, list) else None


def _clean(value, limit=200):
    text = " ".join(str(value or "").split()).strip(".:-–—")
    if text.isupper() or text.islower():
        text = text[:1].upper() + text[1:]
    return text[:limit]


def _flat_blocks(raw_blocks):
    """The model's blocks as a flat list we can check, in the order it wrote them."""
    items = []
    for block in raw_blocks:
        if not isinstance(block, dict):
            continue
        kind = (block.get("kind") or "bullet").strip().lower()
        if kind not in ("sub", "bullet", "important", "mcq", "table"):
            kind = "bullet"
        chapter = _clean(block.get("chapter"))
        topic = _clean(block.get("topic"))
        sub = _clean(block.get("sub"))
        if kind == "table":
            head = [_clean(c, 60) for c in (block.get("head") or [])][:4]
            rows = []
            for row in block.get("rows") or []:
                if not isinstance(row, dict):
                    continue
                cells = [_clean(c, 120) for c in (row.get("cells") or [])][:len(head) or 4]
                if len(cells) >= 2 and any(cells):
                    rows.append({"cells": cells, "quote": " ".join(str(row.get("quote") or "").split())})
            if len(head) >= 2 and len(rows) >= 2:
                items.append((chapter, topic, sub, "table", {"head": head, "rows": rows}))
            continue
        text = " ".join(str(block.get("text") or "").split())
        if not text:
            continue
        quote = " ".join(str(block.get("quote") or "").split())
        items.append((chapter, topic, sub, kind, {"text": text, "quote": quote}))
    return items


def _check(items, text, log):
    """Keep what her words support; count and log the rest."""
    checker = verify.Checker(text)
    kept, dropped = [], []
    for chapter, topic, sub, kind, payload in items:
        if kind == "table":
            rows = [row for row in payload["rows"]
                    if checker.check(" ".join(row["cells"]), row["quote"])[0]]
            if len(rows) >= 2:
                kept.append((chapter, topic, sub, "table",
                             {"head": payload["head"], "rows": [r["cells"] for r in rows]}))
            else:
                dropped.append({"section": topic, "text": "table: " + " / ".join(payload["head"]),
                                "why": "%d row(s) survived" % len(rows)})
            continue
        if kind == "sub":
            kept.append((chapter, topic, sub, kind, payload))
            continue
        ok, why = checker.check(payload["text"], payload["quote"])
        if ok:
            kept.append((chapter, topic, sub, kind, payload))
        else:
            dropped.append({"section": topic, "text": payload["text"], "why": why})
    for row in dropped:
        log("note: dropped (%s): %s" % (row["why"], row["text"][:120]))
    return kept, dropped



def _tokens(text):
    return set(re.findall(r"[a-z]{3,}", (text or "").lower()))


def _same_point(a, b):
    """Two points that say the same thing, even when the model worded them differently."""
    if not a or not b:
        return False
    union = a | b
    return len(a & b) / len(union) >= 0.5


def _dedup(kept, log):
    """Drop what the note already said: the same point twice, and a chapter that only repeats.

    A lecture circles back; the model writes the circle twice. The reader wants each point once,
    in the order she first made it.
    """
    seen, out, removed = [], [], 0
    per_chapter = {}
    for chapter, topic, sub, kind, payload in kept:
        if kind == "table":
            rows = payload.get("rows") or []
            body = " ".join(" ".join((r.get("cells") if isinstance(r, dict) else r) or []) for r in rows)
        else:
            body = payload.get("text") or ""
        tokens = _tokens(body)
        if any(_same_point(tokens, old) for old in seen):
            removed += 1
            per_chapter.setdefault(chapter, [0, 0])[1] += 1
            continue
        seen.append(tokens)
        per_chapter.setdefault(chapter, [0, 0])[0] += 1
        out.append((chapter, topic, sub, kind, payload))
    # a chapter whose points were nearly all repeats adds nothing
    thin = set()
    for chapter, (fresh, repeats) in per_chapter.items():
        if fresh + repeats >= 3 and repeats / (fresh + repeats) >= 0.5 and fresh <= 2:
            thin.add(chapter)
    if thin:
        out = [item for item in out if item[0] not in thin]
        removed += sum(per_chapter[c][0] for c in thin)
    if removed:
        log("note: %d repeated points removed" % removed)
    return out

def _prune_empty(document):
    """No heading stands over nothing: a sub-heading with no point under it, and a topic with
    no block at all, both leave the page."""
    for chapter in document.chapters:
        for topic in chapter["topics"]:
            blocks = topic["blocks"]
            while blocks and blocks[-1].get("kind") == "sub":
                blocks.pop()
            clean = []
            for index, block in enumerate(blocks):
                if block.get("kind") == "sub":
                    nxt = blocks[index + 1] if index + 1 < len(blocks) else None
                    if nxt is None or nxt.get("kind") == "sub":
                        continue
                clean.append(block)
            topic["blocks"] = clean
        chapter["topics"] = [t for t in chapter["topics"] if t["blocks"]]
    document.chapters = [c for c in document.chapters if c["topics"]]
    return document


def _document(kept, lang):
    """Blocks in order, with the sub-topic heading put in front of the blocks it heads."""
    document = Document(lang=lang)
    current = (None, None, None)
    for chapter, topic, sub, kind, payload in kept:
        if kind == "sub":
            document.add(chapter, topic, {"kind": "sub", "text": payload["text"]})
            current = (chapter, topic, sub)
            continue
        if sub and (chapter, topic, sub) != current:
            document.add(chapter, topic, {"kind": "sub", "text": sub})
        current = (chapter, topic, sub)
        document.add(chapter, topic, dict(payload, kind=kind))
    return _prune_empty(document)


def build(text, groq, pause=30, log=None, chunk_sentences=45, lang="en"):
    """The note as a Document, with every sentence checked against her words.

    Returns (document, dropped). document is None when the model gave nothing usable, so the
    caller can fall back. dropped is the list of sentences the checker refused.
    """
    log = log or (lambda *a, **k: None)
    system = SYSTEM_EN if lang == "en" else SYSTEM_AR
    items = []
    for number, chunk in enumerate(_chunks(text, chunk_sentences), start=1):
        try:
            raw = groq.chat_json(system, ASK % (_numbered(chunk), SCHEMA), max_tokens=4000)
        except Exception as exc:                            # noqa: BLE001
            log("note: part %d failed (%s)" % (number, exc))
            if pause:
                time.sleep(pause)
            continue
        blocks = _parse(raw, "blocks")
        if not blocks and len(chunk) > 12:
            # A reply cut off mid-JSON is the usual cause. Ask again in two smaller halves,
            # which keeps each answer well inside the ceiling.
            log("note: part %d unreadable (%r); asking again in halves"
                % (number, (raw or "")[:200]))
            half = len(chunk) // 2
            for piece in (chunk[:half], chunk[half:]):
                try:
                    again = groq.chat_json(system, ASK % (_numbered(piece), SCHEMA), max_tokens=4000)
                except Exception as exc:                    # noqa: BLE001
                    log("note: half failed (%s)" % exc)
                    continue
                got = _parse(again, "blocks")
                if got:
                    items.extend(_tidy(_flat_blocks(got), log))
                else:
                    log("note: half still unreadable: %r" % (again or "")[:200])
        elif not blocks:
            log("note: part %d came back empty; model said: %r"
                % (number, (raw or "")[:300]))
        else:
            items.extend(_tidy(_flat_blocks(blocks), log))
        if pause:
            time.sleep(pause)

    if not items:
        return None, []

    kept, dropped = _check(items, text, log)
    kept = _dedup(kept, log)
    log("note: %d blocks kept, %d dropped" % (len(kept), len(dropped)))
    if not kept:
        return None, dropped
    document = _document(kept, lang)
    document.dropped = len(dropped)
    document.kept = len(kept)
    return document, dropped


def _plain(point):
    """A point with the design's own marks taken out, for checking against the transcript."""
    return " ".join(re.sub(r"[*_]{2}", "", point).split())


def _sentence(point):
    """One short answer point: trimmed, marks kept, trailing stop dropped."""
    return " ".join(str(point).split()).strip(" .،؛;").strip()


def _points_of(answer):
    """An answer that came back as prose, cut at its sentence ends."""
    return [_sentence(part) for part in re.split(r"(?<=[.!?;])\s+|\s+[-–]\s+", answer) if part.strip()]


def build_questions(text, groq, pause=30, log=None, lang="en"):
    """The questions an examiner would ask on the points she stressed."""
    log = log or (lambda *a, **k: None)
    system = SYSTEM_EN if lang == "en" else SYSTEM_AR
    ask = ASK_QUESTIONS_EN if lang == "en" else ASK_QUESTIONS_AR
    try:
        raw = groq.chat_json(system, ask % _numbered(text), max_tokens=2500)
    except Exception as exc:                                # noqa: BLE001
        log("questions failed (%s)" % exc)
        return []
    rows = _parse(raw, "questions") or []
    items, out = [], []
    for row in rows:
        if not isinstance(row, dict):
            continue
        question = " ".join(str(row.get("question") or "").split())
        quote = " ".join(str(row.get("quote") or "").split())
        points = [_sentence(p) for p in (row.get("points") or []) if str(p).strip()]
        if not points:
            answer = " ".join(str(row.get("answer") or "").split())
            points = [p for p in _points_of(answer) if p]
        points = [p for p in points if p][:4]
        if not question or not points:
            continue
        for point in points:
            items.append(("Q", "bullet", _plain(point), quote))
        out.append({"q": question, "points": points, "quote": quote})
    if not items:
        return []
    kept, dropped = verify.check(items, text)
    keep = set(_plain(sentence) for _, _, sentence in kept)
    questions = []
    for row in out:
        points = [p for p in row["points"] if _plain(p) in keep]
        if points:
            questions.append({"q": row["q"], "points": points, "quote": row["quote"]})
    log("questions: %d kept, %d points dropped" % (len(questions), len(dropped)))
    if pause:
        time.sleep(pause)
    return questions[:MAX_QUESTIONS]
