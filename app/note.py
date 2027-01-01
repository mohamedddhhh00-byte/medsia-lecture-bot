# -*- coding: utf-8 -*-
"""The note: the lecture in her order, her emphasised points in her own words."""
import json
import re
import time
from collections import Counter, OrderedDict

STRESS_CUES = ["مهم جدا", "مهم قوي", "مهمة جدا", "دي مهمة", "ده مهم", "مهم", "مهمة",
               "خد بالك", "خلي بالك", "خدوا بالك", "احفظ", "احفظوا", "هنسأل", "هنسال",
               "هيسأل", "في الامتحان", "الامتحان", "أكد", "اكد", "ركز", "ركزوا", "خد قاعدة"]
STRONG_CUES = ["مهم جدا", "مهم قوي", "خد بالك", "خلي بالك", "احفظ", "في الامتحان",
               "هنسأل", "هنسال", "خد قاعدة"]
GENERIC = set("""anterior posterior inferior superior medial lateral upper lower end part parts
border borders boundary boundaries surface surfaces relation relations side sides shape two three
four one level below above covered main common deep superficial internal external left right the of
and by plus form vessel vessels nerve nerves artery arteries vein veins wall walls space organ same
ligament ligaments fossa fossae pelvic ovarian uterine vaginal tubal medially laterally partially
most small large narrow blind tube tubes opening pouch fold folds canal cavity""".split())

LATIN_RUN = re.compile(r"[A-Za-z][A-Za-z\-']+")
SENTENCE_SPLIT = re.compile(r"(?<=[؟?!.])\s+")

MIN_SECTION_SENTENCES = 5
MAX_BULLETS = 5
MAX_BULLET_CHARS = 190
MAX_SECTIONS = 12
MAX_STRESSED = 8


class Note:
    def __init__(self, title="", sections=None, stressed=None, unclear=None):
        self.title = title
        self.sections = sections or []
        self.stressed = stressed or []
        self.unclear = unclear or []

    @property
    def is_empty(self):
        return not any(s.get("bullets") for s in self.sections)


def flat(s):
    return " ".join((s or "").split())


def sentences(text):
    return [s.strip() for s in SENTENCE_SPLIT.split(flat(text)) if len(s.split()) >= 3]


def latin_phrases(text):
    counts = Counter()
    for run in re.finditer(r"((?:[A-Za-z][A-Za-z\-']+)(?:\s+(?:[A-Za-z][A-Za-z\-']+)){0,2})", text):
        words = run.group(1).split()
        for n in (3, 2, 1):
            for i in range(len(words) - n + 1):
                phrase = " ".join(words[i:i + n]).lower()
                if n == 1 and phrase.split()[-1] in GENERIC:
                    continue
                if len(phrase) < 4:
                    continue
                counts[phrase] += 1
    ranked = sorted(counts.items(), key=lambda kv: (-kv[1], -len(kv[0])))
    kept = []
    for phrase, n in ranked:
        if n < 3:
            break
        if any(phrase in k for k in kept):
            continue
        kept.append(phrase)
        if len(kept) >= 16:
            break
    return kept


def dominant(sentence, anchors):
    low = sentence.lower()
    present = [a for a in anchors
               if re.search(r"(?<![A-Za-z])" + re.escape(a) + r"s?(?![A-Za-z])", low)]
    if not present:
        return None
    rank = {a: i for i, a in enumerate(anchors)}
    return min(present, key=lambda a: (rank[a], -len(a)))


ORDINALS = ["الأول", "التاني", "التالت", "الرابع", "الخامس", "السادس", "السابع",
            "التامن", "التاسع", "العاشر", "الحادي عشر", "التاني عشر"]


def extractive(text, title=""):
    sents = sentences(text)
    if not sents:
        return Note(title=title, unclear=["التسجيل مفيهوش كلام كافي يتعمل منه مذكرة."])
    anchors = latin_phrases(text)
    if not anchors:
        return _blocks(sents, title=title, text=text)
    runs = []
    for s in sents:
        dom = dominant(s, anchors)
        if runs and (dom is None or dom == runs[-1][0]):
            runs[-1][1].append(s)
        else:
            runs.append((dom, [s]))
    merged = []
    for dom, group in runs:
        if merged and len(group) < MIN_SECTION_SENTENCES:
            merged[-1][1].extend(group)
        else:
            merged.append([dom, list(group)])
    by_topic = OrderedDict()
    for dom, group in merged:
        by_topic.setdefault(dom, []).extend(group)
    while len(by_topic) > MAX_SECTIONS:
        smallest = min(by_topic.items(), key=lambda kv: len(kv[1]))
        keys = list(by_topic)
        idx = keys.index(smallest[0])
        neighbour = keys[idx - 1] if idx > 0 else keys[1]
        by_topic[neighbour].extend(by_topic.pop(smallest[0]))

    sections = []
    for dom, group in by_topic.items():
        if dom is None:
            continue
        scored = sorted(((len(set(LATIN_RUN.findall(s))), i, s) for i, s in enumerate(group)),
                        key=lambda t: (-t[0], t[1]))[:MAX_BULLETS]
        bullets = []
        for _, _, s in sorted(scored, key=lambda t: t[1]):
            s = flat(s).strip(" ،,.؟!؛:")
            if len(s) > MAX_BULLET_CHARS:
                s = s[:MAX_BULLET_CHARS].rsplit(" ", 1)[0] + "…"
            bullets.append(s)
        sections.append({"term": dom[:1].upper() + dom[1:], "label": "", "bullets": bullets})

    stressed, seen = [], set()
    for s in sents:
        quote = flat(s)
        if not any(c in quote for c in STRESS_CUES) or quote in seen or len(quote.split()) < 6:
            continue
        if quote.endswith("؟") and not any(c in quote for c in ("هنسأل", "الامتحان")):
            continue
        if not any(c in quote for c in STRONG_CUES) and not LATIN_RUN.search(quote):
            continue
        seen.add(quote)
        topic = next((sec["term"] for sec in sections if sec["term"].lower() in quote.lower()),
                     sections[0]["term"] if sections else "")
        stressed.append({"topic": topic, "quote": quote})
        if len(stressed) >= MAX_STRESSED:
            break
    return Note(title=title, sections=sections, stressed=stressed, unclear=unclear_points(text))


def _blocks(sents, title="", text=""):
    per = max(6, len(sents) // 8)
    sections = []
    for i in range(0, len(sents), per):
        block = sents[i:i + per]
        bullets = []
        for s in block[:MAX_BULLETS]:
            s = flat(s).strip(" ،,.؟!؛:")
            if len(s) > MAX_BULLET_CHARS:
                s = s[:MAX_BULLET_CHARS].rsplit(" ", 1)[0] + "…"
            bullets.append(s)
        if bullets:
            n = len(sections)
            sections.append({"term": "الجزء " + ORDINALS[min(n, len(ORDINALS) - 1)],
                             "label": "", "bullets": bullets})
    stressed, seen = [], set()
    for s in sents:
        quote = flat(s)
        if not any(c in quote for c in STRESS_CUES) or quote in seen or len(quote.split()) < 6:
            continue
        if quote.endswith("؟") and not any(c in quote for c in ("هنسأل", "الامتحان")):
            continue
        if not any(c in quote for c in STRONG_CUES) and not LATIN_RUN.search(quote):
            continue
        seen.add(quote)
        stressed.append({"topic": "", "quote": quote})
        if len(stressed) >= MAX_STRESSED:
            break
    return Note(title=title, sections=sections[:MAX_SECTIONS], stressed=stressed,
                unclear=unclear_points(text))


def unclear_points(text, audio_path=None):
    notes = []
    words = flat(text).split()
    for i in range(len(words) - 1):
        a = re.sub(r"[^\w\u0600-\u06FF]", "", words[i])
        b = re.sub(r"[^\w\u0600-\u06FF]", "", words[i + 1])
        if len(a) > 2 and a == b:
            notes.append("تكرار في الكلام: «%s»" % " ".join(words[max(0, i - 4):i + 5]))
            if len(notes) >= 3:
                break
    if audio_path:
        notes.extend(_silences(audio_path))
    return notes


def _silences(audio_path, min_gap=25):
    import shutil
    import subprocess
    exe = shutil.which("ffmpeg") or "/opt/instinct/media/bin/ffmpeg"
    if not shutil.which(exe):
        return []
    try:
        proc = subprocess.run([exe, "-hide_banner", "-nostats", "-i", audio_path,
                               "-af", "silencedetect=noise=-35dB:d=%d" % min_gap,
                               "-f", "null", "-"], capture_output=True, text=True, timeout=900)
    except Exception:                                  # noqa: BLE001
        return []
    out = []
    for m in re.finditer(r"silence_start: ([\d.]+)", proc.stderr or ""):
        at = float(m.group(1))
        out.append("سكوت حوالي %d ثانية عند الدقيقة %d:%02d — يمكن يكون فيه كلام ضاع."
                   % (min_gap, int(at // 60), int(at % 60)))
        if len(out) >= 3:
            break
    return out


SYSTEM = ("أنت بتنظم مذكرة من تفريغ محاضرة طب بالعامية المصرية مع مصطلحات إنجليزي. "
          "شغلك تنظيم مش تأليف: بتنظم كلام الدكتورة وتختار النقط اللي شددت عليها. "
          "ممنوع تماماً تكتب أي جملة طبية من عندك.")

INSTRUCTIONS = """عندك جزء من تفريغ المحاضرة. رجّع JSON بس:
{{"sections":[{{"term":"<المصطلح الإنجليزي زي ما هو مكتوب>",
               "label":"<لابل قصير بالعامية المصرية>",
               "bullets":["<جملة منقولة حرفياً من النص>"]}}],
  "stressed":[{{"topic":"<المصطلح الإنجليزي>","quote":"<جملة الدكتورة حرفياً>"}}]}}

قواعد:
1. كل bullet وكل quote منقول حرفياً من النص، نفس الكلمات ونفس الترتيب. ممنوع إعادة صياغة أو دمج جملتين.
2. لو مش لاقي جملة حرفية تنفع، سيبها. متخترعش.
3. الـ label بس هو اللي تكتبه بكلامك، ٢-٤ كلمات.
4. stressed: بس الجمل اللي أكدت عليها (مهم، خد بالك، احفظ، في الامتحان، هنسأل).
5. رتّب الأقسام بترتيب المحاضرة.

النص:
{chunk}
"""


def _chunks(text, chunk_tokens=2000):
    chunk, size = [], 0
    for s in sentences(text):
        n = max(1, len(s) // 3)
        if chunk and size + n > chunk_tokens:
            yield " ".join(chunk)
            chunk, size = [], 0
        chunk.append(s)
        size += n
    if chunk:
        yield " ".join(chunk)


def _parse(content):
    content = re.sub(r"^```(?:json)?|```$", "", (content or "").strip(), flags=re.M).strip()
    try:
        return json.loads(content)
    except ValueError:
        i, j = content.find("{"), content.rfind("}")
        if i >= 0 and j > i:
            return json.loads(content[i:j + 1])
        raise


def from_model(text, groq, title="", pause=30, log=None):
    log = log or (lambda *a, **k: None)
    whole = flat(text)
    sections, stressed = [], []
    for chunk in _chunks(text):
        payload = _parse(groq.chat_json(SYSTEM, INSTRUCTIONS.format(chunk=chunk)))
        for raw in payload.get("sections") or []:
            bullets = [flat(b) for b in (raw.get("bullets") or []) if len(flat(b)) >= 20]
            good = [b for b in bullets if b in whole]
            if len(good) != len(bullets):
                log("dropped %d invented bullet(s)" % (len(bullets) - len(good)))
            if good:
                sections.append({"term": flat(raw.get("term")),
                                 "label": flat(raw.get("label")), "bullets": good})
        for raw in payload.get("stressed") or []:
            quote = flat(raw.get("quote"))
            if len(quote) >= 20 and quote in whole:
                stressed.append({"topic": flat(raw.get("topic")), "quote": quote})
            elif quote:
                log("dropped an invented stressed point")
        if pause:
            time.sleep(pause)
    if not sections:
        return None
    seen, unique = set(), []
    for point in stressed:
        if point["quote"] in seen:
            continue
        seen.add(point["quote"])
        unique.append(point)
    merged, seen_bullets = [], set()
    for sec in sections:
        bullets = [b for b in sec["bullets"] if b not in seen_bullets]
        if not bullets:
            continue
        seen_bullets.update(bullets)
        merged.append({"term": sec["term"], "label": sec["label"], "bullets": bullets[:5]})
    if not merged:
        return None
    return Note(title=title, sections=merged[:MAX_SECTIONS], stressed=unique[:MAX_STRESSED],
                unclear=unclear_points(text))


def build_note(text, groq=None, title="", engine="llm", audio_path=None, log=None,
               pause=30):
    log = log or (lambda *a, **k: None)
    note = None
    if engine == "llm" and groq is not None:
        try:
            note = from_model(text, groq, title=title, log=log, pause=pause)
        except Exception as exc:                       # noqa: BLE001
            log("model note failed (%s), falling back to the extractor" % exc)
            note = None
    if note is None or note.is_empty:
        note = extractive(text, title=title)
    if audio_path:
        for line in _silences(audio_path):
            if line not in note.unclear:
                note.unclear.append(line)
    return note
