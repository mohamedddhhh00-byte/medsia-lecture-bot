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
    "lecturer speaking Egyptian Arabic. Rules, all of them strict:\n"
    "1. Write every sentence in English. Keep every medical term in Latin script exactly as the "
    "lecturer said it (ovary, broad ligament, ampulla, internal iliac artery).\n"
    "2. Never add a fact, a number, a relation, or an example she did not say. If she did not say "
    "it, it is not in the note.\n"
    "3. Follow her order. Give every block a chapter (a big division of the lecture), a topic "
    "(a subject inside the chapter) and, when it needs one, a sub-topic.\n"
    "4. Every block carries a quote: the exact Arabic words from the transcript that say it. "
    "Copy the quote character for character. Do not translate it, do not tidy it, do not shorten "
    "it below the words that carry the claim.\n"
    "5. kind is one of: bullet (one point), sub (a sub-topic heading), important (something she "
    "flagged as important or examinable), mcq (a point she framed as an exam question), "
    "table (a comparison or a classification she gave as parallel items).\n"
    "6. A table has head (the column titles) and rows, and every row carries its own quote. Use "
    "a table only when she listed things side by side (two structures compared, a classification "
    "with members). At least two rows, at most four columns.\n"
    "7. One sentence per block, no sentence over 30 words.\n"
    "Answer with JSON only."
)

SYSTEM_AR = (
    "أنت بتكتب مذكرة مراجعة لطالب طب من تفريغ محاضرة لدكتور بيتكلم مصري. القواعد كلها إلزامية:\n"
    "1. اكتب الجملة بالمصري زي ما الدكتور قالها، من غير ما تعيد صياغتها. المصطلحات الطبية "
    "باللاتيني زي ما هي (ovary, broad ligament).\n"
    "2. ممنوع تضيف معلومة أو رقم أو علاقة أو مثال مش موجود في التفريغ.\n"
    "3. امشي على ترتيب المحاضرة. كل بلوك ليه chapter (فصل) و topic (موضوع) و sub (موضوع فرعي) "
    "لو محتاج.\n"
    "4. كل بلوك معاه quote: كلام الدكتور الحرفي اللي بيقول الحاجة دي، منقول حرفيًا من التفريغ.\n"
    "5. kind واحدة من: bullet، sub، important، mcq، table.\n"
    "6. الجدول ليه head (عناوين الأعمدة) و rows، وكل صف معاه quote بتاعه. استخدم الجدول لما "
    "الدكتور يقارن حاجتين أو يصنّف حاجة لأجزاء. صفين على الأقل، 4 أعمدة كتير.\n"
    "7. جملة واحدة في كل بلوك، مش أكتر من 30 كلمة.\n"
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
    "would ask on those points, in English, and answer each one in one English sentence taken "
    "from what she said. Every answer carries the exact Arabic words from the transcript that "
    "support it. At most 10. JSON only, in this shape: "
    '{"questions": [{"question": "...", "answer": "...", "quote": "..."}]}'
)

ASK_QUESTIONS_AR = (
    "التفريغ، جمل مرقّمة.\n\n%s\n\n"
    "الدكتور شدّد على نقط معينة أو قال إنها مهمة أو بتيجي في الامتحان. اكتب الأسئلة اللي ممكن "
    "تيجي على النقط دي، بالمصري، وكل إجابة تكون جملة واحدة من كلامه هو، ومعاها الاقتباس الحرفي "
    "من التفريغ اللي بيسندها. 10 أسئلة كتير. رد بـ JSON بس، بالشكل ده: "
    '{"questions": [{"question": "...", "answer": "...", "quote": "..."}]}'
)

MAX_QUESTIONS = 10
MAX_CHAPTERS = 20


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


def _clean(value, limit=90):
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
            head = [_clean(c, 40) for c in (block.get("head") or [])][:4]
            rows = []
            for row in block.get("rows") or []:
                if not isinstance(row, dict):
                    continue
                cells = [_clean(c, 60) for c in (row.get("cells") or [])][:len(head) or 4]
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
    return document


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
        if not blocks:
            log("note: part %d came back empty" % number)
        else:
            items.extend(_flat_blocks(blocks))
        if pause:
            time.sleep(pause)

    if not items:
        return None, []

    kept, dropped = _check(items, text, log)
    log("note: %d blocks kept, %d dropped" % (len(kept), len(dropped)))
    if not kept:
        return None, dropped
    document = _document(kept, lang)
    document.dropped = len(dropped)
    document.kept = len(kept)
    return document, dropped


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
    items, pairs = [], []
    for row in rows:
        if not isinstance(row, dict):
            continue
        question = " ".join(str(row.get("question") or "").split())
        answer = " ".join(str(row.get("answer") or "").split())
        quote = " ".join(str(row.get("quote") or "").split())
        if not question or not answer:
            continue
        items.append(("Q", "bullet", answer, quote))
        pairs.append((question, answer))
    if not items:
        return []
    kept, dropped = verify.check(items, text)
    keep = set(sentence for _, _, sentence in kept)
    out = [(q, a) for q, a in pairs if a in keep][:MAX_QUESTIONS]
    log("questions: %d kept, %d dropped" % (len(out), len(dropped)))
    if pause:
        time.sleep(pause)
    return out
