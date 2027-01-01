# -*- coding: utf-8 -*-
"""The PDFs, in Medsia's own clothes.

Medsia's identity, taken from the site: deep green and gold on warm paper, Source Serif for the
titles, Inter for the Latin text, Noto Naskh for the Arabic. The structure follows the sample the
student approved (numbered sections, sub-topic pills, ❖ sub-headings, IMPORTANT and MCQ boxes,
tables, figures), but the colours, the marks and the footer are Medsia's, not anyone else's.

Four documents come out of here: the medical note, the questions, the verbatim transcript, and the
pictures of a lecture. The shape of all four is frozen: Mohamed approved it on 1 January 2027 and
it changes only when he asks. DESIGN.md holds the spec and docs/samples/ holds the approved pages.
"""
import html
import os
import re

from .note import flat, sentences

# -- Medsia's palette (medsia.surge.sh) ------------------------------------
GREEN = "#0a7a58"
GREEN_DEEP = "#0b4a3a"
INK = "#16342c"
MUTED = "#55746b"
MINT = "#e6f6ee"
MINT_LINE = "#bfe3d4"
GOLD = "#997415"
GOLD_SOFT = "#c39a52"
GOLD_BG = "#f7efd6"
PAPER = "#fbf6e8"
RED = "#c13d50"
RED_BG = "#fbe9ec"
LINE = "#e3ece7"

BLOCK_WORDS = 58
LATIN = re.compile(r"([A-Za-z][A-Za-z0-9\-']*(?:\s+[A-Za-z][A-Za-z0-9\-']*)*)")


def esc(t):
    return html.escape(t or "", quote=False)


def with_terms(t):
    """Arabic line with the Latin term marked, and the space beside it kept.

    A Latin run inside an Arabic line has to be isolated: without it the renderer drops the
    space between the two scripts and the line reads wrong.
    """
    return LATIN.sub(lambda m: '<b class="en" dir="ltr">%s</b>' % m.group(1), esc(t))


def clock(seconds):
    total = int(round(seconds or 0))
    h, rem = divmod(total, 3600)
    m, s = divmod(rem, 60)
    return "%d:%02d:%02d" % (h, m, s) if h else "%02d:%02d" % (m, s)


def blocks_of(text, duration):
    """Her sentences in order, each block stamped with the time it comes from."""
    sents = sentences(text) or [flat(text)]
    total = max(1, len(text.split()))
    out, current, words, done = [], [], 0, 0
    for sentence in sents:
        current.append(sentence)
        words += len(sentence.split())
        if words >= BLOCK_WORDS:
            out.append((done / total * duration, " ".join(current)))
            done += words
            current, words = [], 0
    if current:
        out.append((done / total * duration, " ".join(current)))
    return out


CSS = """
@font-face { font-family: 'Inter'; src: url('%(inter)s') format('woff2'); font-weight: 400; }
@font-face { font-family: 'Inter'; src: url('%(inter)s') format('woff2'); font-weight: 700; }
@font-face { font-family: 'Serif4'; src: url('%(serif)s') format('woff2'); font-weight: 400; }
@font-face { font-family: 'Serif4'; src: url('%(serif)s') format('woff2'); font-weight: 700; }
@font-face { font-family: 'Naskh'; src: url('%(naskh)s') format('woff2'); font-weight: 400; }
@font-face { font-family: 'Naskh'; src: url('%(naskh_bold)s') format('truetype'); font-weight: 700; }
@font-face { font-family: 'Mark'; src: url('%(mark)s') format('truetype'); }

@page {
  size: A4; margin: 30pt 24pt 34pt 24pt;
  @bottom-left { content: "MEDSIA"; font-family: 'Inter'; font-size: 7.4pt; letter-spacing: 1.4pt;
                 color: %(gold)s; direction: ltr; }
  @bottom-right { content: counter(page) " / " counter(pages); font-family: 'Inter';
                  font-size: 7.4pt; color: %(muted)s; direction: ltr; }
}
html, body { margin: 0; padding: 0; }
body { font-family: 'Inter'; font-size: 10.4pt; line-height: 1.55; color: %(ink)s; }
body.ar { font-family: 'Naskh'; font-size: 11pt; line-height: 1.75; direction: rtl; text-align: right; }
b { font-weight: 700; }
b.en { unicode-bidi: isolate; direction: ltr; }

/* -- the first page ---------------------------------------------------- */
.head { margin-bottom: 9pt; direction: ltr; text-align: left; }
.head table { width: 100%%; border-collapse: collapse; }
.head td { vertical-align: middle; padding: 0; text-align: left; }
.head .logo { width: 118pt; }
.head .who { text-align: right; font-family: 'Inter'; font-size: 7.6pt; letter-spacing: 1.6pt;
             color: %(gold)s; }

.banner { background: %(green)s; border-radius: 9pt; padding: 5pt; }
.banner .inner { border: 1.1pt dashed rgba(255,255,255,0.82); border-radius: 6pt;
                 padding: 13pt 18pt 12pt 18pt; }
.banner h1 { font-family: 'Serif4'; font-style: italic; font-weight: 700; font-size: 19pt;
             color: #ffffff; margin: 0; }
.banner .sub { font-family: 'Inter'; font-size: 9pt; color: #dff0e8; margin-top: 3pt;
                direction: ltr; text-align: left; }
body.ar .banner .sub { font-family: 'Naskh'; font-size: 10pt; direction: rtl; text-align: right; }

.meta { margin: 7pt 0 0 0; text-align: center; direction: rtl; font-family: 'Naskh';
         font-size: 9.4pt; color: %(muted)s; }
.meta span { padding: 0 3pt; }
.chips { margin: 7pt 0 0 0; direction: ltr; text-align: left; }
.chips .chip { font-family: 'Inter'; font-size: 7.6pt; color: %(green_deep)s; background: %(mint)s;
               border: 0.5pt solid %(mint_line)s; border-radius: 8pt; padding: 2pt 8pt;
               margin-right: 4pt; }

/* -- the numbered section ---------------------------------------------- */
.sec { margin: 14pt 0 6pt 0; page-break-after: avoid; background: %(mint)s; border-radius: 8pt; }
.sec table { width: 100%%; border-collapse: collapse; }
.sec td { padding: 0; vertical-align: middle; }
.sec td.n { width: 62pt; background: %(green)s; color: #ffffff; font-family: 'Serif4';
            font-style: italic; font-weight: 700; font-size: 27pt; text-align: center;
            padding: 7pt 0; border-radius: 8pt 0 0 8pt; }
.sec td.t { color: %(green_deep)s; font-family: 'Serif4'; font-weight: 700; font-size: 13.6pt;
            padding: 9pt 12pt; }
body.ar .sec td.n { border-radius: 0 8pt 8pt 0; }
body.ar .sec td.t { font-family: 'Naskh'; font-weight: 700; }

/* -- the sub-topic pill ------------------------------------------------ */
.pill { margin: 11pt 0 5pt 0; page-break-after: avoid; }
.pill span { display: inline-block; background: %(green_deep)s; color: #ffffff;
             font-family: 'Inter'; font-weight: 700; font-size: 11.6pt; padding: 4pt 13pt;
             border-radius: 13pt; }
.pill i { color: %(gold_soft)s; font-style: normal; margin-right: 6pt; font-family: 'Mark'; }
body.ar .pill span { font-family: 'Naskh'; font-size: 12pt; }

/* -- the ❖ sub-heading ------------------------------------------------- */
h3 { font-family: 'Inter'; font-size: 10.6pt; font-weight: 700; font-style: italic;
     color: %(green)s; margin: 9pt 0 3pt 0; page-break-after: avoid;
     border-bottom: 0.7pt solid %(mint_line)s; padding-bottom: 2pt; }
h3 .dia { color: %(gold)s; font-style: normal; margin-right: 4pt; font-family: 'Mark'; }
body.ar h3 { font-family: 'Naskh'; font-size: 11.6pt; }

/* -- bullets ----------------------------------------------------------- */
ul.b { list-style: none; margin: 0 0 5pt 0; padding: 0; }
ul.b li { position: relative; padding-left: 14pt; margin-bottom: 3pt; page-break-inside: avoid; }
ul.b li:before { content: ""; position: absolute; left: 1pt; top: 6pt; width: 4.6pt; height: 4.6pt;
                 border-radius: 50%%; background: %(green)s; }
ul.b ul li:before { background: #ffffff; border: 0.9pt solid %(gold)s; width: 4pt; height: 4pt; }
ul.b ul { margin-top: 2pt; }
body.ar ul.b li { padding-left: 0; padding-right: 14pt; }
body.ar ul.b li:before { left: auto; right: 1pt; }

/* -- boxes ------------------------------------------------------------- */
.box { border-radius: 5pt; padding: 7pt 10pt; margin: 8pt 0; page-break-inside: avoid; }
.box .tag { display: inline-block; font-family: 'Inter'; font-size: 7.2pt; font-weight: 700;
            letter-spacing: 0.9pt; color: #ffffff; padding: 2pt 7pt; border-radius: 2pt; }
.box p { margin: 4pt 0 0 0; }
.imp { background: %(red_bg)s; border-left: 3pt solid %(red)s; }
.imp .tag { background: %(red)s; }
.mcq { background: %(gold_bg)s; border-left: 3pt solid %(gold)s; }
.mcq .tag { background: %(gold)s; }
body.ar .imp { border-left: 0; border-right: 3pt solid %(red)s; }
body.ar .mcq { border-left: 0; border-right: 3pt solid %(gold)s; }

/* -- tables ------------------------------------------------------------ */
table.tbl { width: 100%%; border-collapse: collapse; margin: 8pt 0 10pt 0; font-size: 9.6pt;
            page-break-inside: avoid; }
table.tbl th { background: %(mint)s; color: %(green_deep)s; font-weight: 700; text-align: left;
               padding: 5pt 7pt; border-bottom: 1.2pt solid %(green)s; }
table.tbl td { padding: 5pt 7pt; border-bottom: 0.5pt solid %(line)s; vertical-align: top; }
table.tbl tr:nth-child(even) td { background: #fcfdfa; }
body.ar table.tbl th { text-align: right; }

/* -- figures ----------------------------------------------------------- */
figure { margin: 10pt 0 12pt 0; text-align: center; page-break-inside: avoid; }
table.figrow { width: 100%%; table-layout: fixed; border-collapse: separate; border-spacing: 8pt 0;
               margin: 6pt 0 4pt 0; }
table.figrow td { vertical-align: top; text-align: center; }
figure img { max-width: 100%%; max-height: 200pt; border: 0.7pt solid %(mint_line)s; padding: 2pt;
             background: #ffffff; }
figcaption { font-family: 'Inter'; font-size: 8.2pt; color: %(muted)s; margin-top: 4pt; }

/* -- questions --------------------------------------------------------- */
.strip { margin: 10pt 0 13pt 0; background: %(mint)s; border-radius: 6pt; }
.strip table { width: 100%%; border-collapse: collapse; }
.strip td { padding: 0; vertical-align: middle; }
.strip td.star { width: 48pt; background: %(green_deep)s; color: #ffffff; text-align: center;
                 font-family: 'Mark'; font-size: 17pt; padding: 9pt 0;
                 border-radius: 6pt 0 0 6pt; }
.strip td.t { font-family: 'Serif4'; font-style: italic; font-weight: 700; font-size: 13.2pt;
              color: %(green_deep)s; padding: 9pt 14pt; }

.qa { margin: 0 0 6pt 0; page-break-inside: avoid; }
.qa .head { margin: 0 0 5pt 0; }
.qa .qno { display: inline-block; background: %(green_deep)s; color: #ffffff; font-family: 'Inter';
           font-weight: 700; font-size: 9pt; padding: 2.5pt 8pt; border-radius: 3pt;
           margin-right: 7pt; }
.qa .q { font-family: 'Serif4'; font-weight: 700; color: %(green_deep)s; font-size: 11.4pt; }
.qa .lab { font-family: 'Inter'; font-weight: 700; font-size: 9.2pt; color: %(green)s;
           letter-spacing: 0.3pt; border-bottom: 1.4pt solid %(gold_soft)s; display: inline-block;
           padding-bottom: 1pt; margin: 3pt 0 4pt 0; }
.qa .sub2q { font-family: 'Inter'; font-weight: 700; font-size: 9.6pt; color: %(green_deep)s;
             border-bottom: 1pt solid %(mint_line)s; display: inline-block; margin: 5pt 0 3pt 0;
             padding-bottom: 1pt; }
.qa p.plain { margin: 0 0 4pt 0; color: #2d4a41; }
u, .ul { text-decoration: none; border-bottom: 1pt solid %(gold)s; padding-bottom: 0.4pt; }
.said { margin: 7pt 0 12pt 0; page-break-inside: avoid; background: %(mint)s; border-right: 3.4pt solid %(green)s;
        border-radius: 4pt; padding: 7pt 11pt 8pt 11pt; direction: rtl; text-align: right; }
.said .who { font-family: 'Naskh'; font-weight: 700; font-size: 9.6pt; color: %(green_deep)s;
             margin: 0 0 3pt 0; }
.said p { font-family: 'Naskh'; font-size: 10.2pt; line-height: 1.85; color: #23423a; margin: 0; }
.qsep { border-top: 0.9pt dashed %(mint_line)s; margin: 0 0 11pt 0; }

/* -- transcript -------------------------------------------------------- */
.tblock { margin: 0 0 7pt 0; padding-left: 44pt; position: relative; }
.tblock .ts { position: absolute; left: 0; top: 5pt; font-family: 'Inter'; font-size: 7.4pt;
              color: %(gold_soft)s; }
.tblock p { margin: 0; }

.unclear { margin-top: 14pt; border-top: 0.7pt solid %(line)s; padding-top: 7pt; }
.unclear h3 { color: %(muted)s; border: 0; }
.unclear p { color: %(muted)s; font-size: 9pt; margin: 0; }

/* -- the pictures document --------------------------------------------- */
.doc-title { font-family: 'Serif4'; font-weight: 700; font-size: 20pt; color: #1d2b26; margin: 0 0 5pt 0; }
.doc-rule { border-top: 0.8pt solid %(gold_soft)s; margin: 0 0 12pt 0; }
.band { background: %(mint)s; padding: 6pt 9pt; margin: 13pt 0 3pt 0; border-left: 4pt solid %(green)s;
        page-break-after: avoid; }
.band .n { font-family: 'Serif4'; font-style: italic; font-weight: 700; color: %(green)s;
           font-size: 11.6pt; margin-right: 9pt; }
.band .t { font-family: 'Inter'; font-weight: 700; color: %(green_deep)s; font-size: 11.4pt; }
.sub2 { font-family: 'Inter'; font-weight: 700; font-size: 10.4pt; color: #1d2b26; margin: 9pt 0 6pt 0;
        border-bottom: 0.7pt dotted %(gold_soft)s; padding-bottom: 3pt; }
table.figs { width: 100%%; table-layout: fixed; border-collapse: separate; border-spacing: 7pt 0;
             margin: 0 0 9pt 0; }
table.figs td { width: 50%%; vertical-align: top; }
.figbox { border: 0.7pt solid %(mint_line)s; padding: 6pt; text-align: center;
          page-break-inside: avoid; }
.figbox img { max-width: 100%%; max-height: 200pt; }
.figbox .cap { font-family: 'Inter'; font-size: 8.2pt; color: #4a5f57; margin-top: 4pt; }
"""


# Keep a section bar, its sub-heading and a box on one page: a bar split across a page
# break leaves a numbered badge with no title on the next page.
NO_SPLIT = '''
.sec, .sec table, .pill, .box { break-inside: avoid; page-break-inside: avoid; }
.pill, h3 { break-after: avoid; page-break-after: avoid; }
figcaption { break-before: avoid; }
'''


def _css(fonts):
    return (CSS % dict(
        green=GREEN, green_deep=GREEN_DEEP, ink=INK, muted=MUTED, mint=MINT, mint_line=MINT_LINE,
        gold=GOLD, gold_soft=GOLD_SOFT, gold_bg=GOLD_BG, paper=PAPER, red=RED, red_bg=RED_BG,
        line=LINE,
        inter="file://" + os.path.abspath(fonts["inter"]),
        serif="file://" + os.path.abspath(fonts["serif"]),
        naskh="file://" + os.path.abspath(fonts["naskh"]),
        naskh_bold="file://" + os.path.abspath(fonts["naskh_bold"]),
        mark="file://" + os.path.abspath(_mark_font(fonts)),
    )) + NO_SPLIT


def _mark_font(fonts):
    """A face with the marks the design uses (★ and ❖); Inter has neither."""
    here = os.path.dirname(os.path.abspath(fonts.get("inter") or __file__))
    for name in ("DejaVuSans.ttf", "DejaVuSans-Bold.ttf"):
        path = os.path.join(here, name)
        if os.path.exists(path):
            return path
    return os.path.abspath(fonts.get("inter") or __file__)


def _head(title, subtitle, chips, fonts, logo=None):
    mark = ""
    if logo and os.path.exists(logo):
        mark = '<img class="logo" src="file://%s">' % os.path.abspath(logo)
    chip_html = "".join('<span class="chip">%s</span>' % esc(c) for c in chips or [])
    return ('<div class="head"><table><tr><td>%s</td>'
            '<td class="who">MEDSIA</td></tr></table></div>'
            '<div class="banner"><div class="inner"><h1>%s</h1>%s</div></div>'
            '<div class="chips">%s</div>'
            % (mark, esc(title), ('<div class="sub">%s</div>' % esc(subtitle)) if subtitle else "",
               chip_html))


def _blocks_html(blocks, arabic):
    out, bullets, nested = [], [], []
    text_fn = with_terms if arabic else esc

    def flush():
        if bullets or nested:
            items = "".join("<li>%s</li>" % b for b in bullets)
            if nested:
                items += "<ul>%s</ul>" % "".join("<li>%s</li>" % b for b in nested)
            out.append('<ul class="b">%s</ul>' % items)
            del bullets[:]
            del nested[:]

    for block in blocks:
        kind = block.get("kind")
        if kind == "sub":
            flush()
            out.append('<h3><span class="dia">❖</span>%s</h3>' % esc(block["text"]))
        elif kind == "bullet":
            (nested if block.get("level") == 2 else bullets).append(text_fn(block["text"]))
        elif kind == "table":
            flush()
            out.append(_table(block))
        else:
            flush()
            tag = "IMPORTANT" if kind == "important" else "MCQ POINT"
            cls = "imp" if kind == "important" else "mcq"
            out.append('<div class="box %s"><span class="tag">%s</span><p>%s</p></div>'
                       % (cls, tag, text_fn(block["text"])))
    flush()
    return "".join(out)


def _table(block):
    head = "".join("<th>%s</th>" % esc(c) for c in block.get("head") or [])
    rows = "".join("<tr>%s</tr>" % "".join("<td>%s</td>" % esc(c) for c in row)
                   for row in block.get("rows") or [])
    return '<table class="tbl"><thead><tr>%s</tr></thead><tbody>%s</tbody></table>' % (head, rows)


def _figures(images):
    """The pictures under their topic: one across, or two side by side in thin frames."""
    if not images:
        return ""
    def cell(image):
        return ('<td><figure><img src="file://%s"><figcaption>%s</figcaption></figure></td>'
                % (os.path.abspath(image["path"]), esc(image.get("caption") or "")))
    if len(images) == 1:
        return '<table class="figrow"><tr>%s</tr></table>' % cell(images[0])
    rows = []
    for start in range(0, len(images), 2):
        pair = images[start:start + 2]
        cells = "".join(cell(image) for image in pair)
        if len(pair) == 1:
            cells += "<td></td>"
        rows.append("<tr>%s</tr>" % cells)
    return '<table class="figrow">%s</table>' % "".join(rows)


def note_html(document, chips, subtitle="", unclear=None, fonts=None, logo=None):
    fonts = fonts or {}
    arabic = getattr(document, "lang", "en") != "en"
    body = []
    chapter_no = 0
    for chapter in document.chapters:
        if chapter.get("title"):
            chapter_no += 1
            body.append('<div class="sec"><table><tr><td class="n">%02d</td>'
                        '<td class="t">%s</td></tr></table></div>'
                        % (chapter_no, esc(chapter["title"])))
        for topic in chapter["topics"]:
            body.append('<div class="pill"><span><i>❖</i>%s</span></div>' % esc(topic["title"]))
            body.append(_blocks_html(topic.get("blocks") or [], arabic))
            body.append(_figures(topic.get("images") or []))
    unclear_html = ""
    if unclear:
        unclear_html = ('<div class="unclear"><h3>Not clear in the recording · اللي مش واضح</h3>'
                        "<p>%s</p></div>" % esc(" · ".join(unclear)))
    return ('<!doctype html><html dir="%s" lang="%s"><head><meta charset="utf-8"><style>%s</style>'
            "</head><body class=\"%s\">%s%s%s</body></html>"
            % ("rtl" if arabic else "ltr", "ar" if arabic else "en", _css(fonts),
               "ar" if arabic else "",
               _head(document.title or "Lecture Note", subtitle, chips, fonts, logo),
               "".join(body), unclear_html))


def verbatim_html(text, duration, title, subtitle, chips, fonts=None, logo=None, meta=None):
    """Her words, in order, each stretch stamped with the minute it was said."""
    fonts = fonts or {}
    blocks = "".join('<div class="tblock"><span class="ts">%s</span><p>%s</p></div>'
                     % (clock(at), with_terms(chunk)) for at, chunk in blocks_of(text, duration))
    line = ""
    if meta:
        line = ('<div class="meta">%s</div>'
                % " · ".join('<span>%s</span>' % esc(part) for part in meta if part))
    return ('<!doctype html><html dir="rtl" lang="ar"><head><meta charset="utf-8"><style>%s</style>'
            '</head><body class="ar">%s%s%s</body></html>'
            % (_css(fonts), _head(title, subtitle, None, fonts, logo), line, blocks))


NUM = re.compile(r"(?<![\w.])(\d+(?:[.,]\d+)?)(%?)")


def _rich(text):
    """Answer text with the design's marks: **bold**, __underlined__, and numbers underlined."""
    out = esc(text)
    out = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", out)
    out = re.sub(r"__(.+?)__", r'<span class="ul">\1</span>', out)
    parts, last = [], 0
    for match in NUM.finditer(out):
        parts.append(out[last:match.start()])
        parts.append('<span class="ul">%s%s</span>' % (match.group(1), match.group(2)))
        last = match.end()
    parts.append(out[last:])
    return "".join(parts)


def _answer_bits(item):
    """(question, [(sub-heading or None, [points])], her words)."""
    if isinstance(item, dict):
        question = item.get("q") or item.get("question") or ""
        doctor = item.get("doctor") or item.get("quote") or ""
        sections = []
        for sec in item.get("sections") or []:
            points = [b for b in (sec.get("bullets") or []) if b]
            if points:
                sections.append((sec.get("title") or None, points))
        points = [b for b in (item.get("points") or item.get("bullets") or []) if b]
        if points:
            sections.insert(0, (None, points))
        if not sections:
            answer = " ".join(str(item.get("answer") or "").split())
            if answer:
                sections = [(None, [answer])]
        return question, sections, doctor
    question, answer = item[0], item[1] if len(item) > 1 else ""
    return question, [(None, [" ".join(str(answer).split())])], ""


def questions_html(pairs, title, subtitle, chips, fonts=None, logo=None,
                   strip="Important Exam Questions", said="كلام الدكتور:", answer="Answer"):
    """One question to a block: the number, the question, the answer in points, her own words."""
    fonts = fonts or {}
    out = []
    if strip:
        out.append('<div class="strip"><table><tr><td class="star">\u2605</td>'
                   '<td class="t">%s</td></tr></table></div>' % esc(strip))
    items = [item for item in pairs if _answer_bits(item)[0]]
    for number, item in enumerate(items, start=1):
        question, sections, doctor = _answer_bits(item)
        body = ['<div class="qa"><div class="head"><span class="qno">Q%d:</span>'
                '<span class="q">%s</span></div>' % (number, esc(question)),
                '<div class="lab">%s</div>' % esc(answer)]
        for sub, points in sections:
            if sub:
                body.append('<div class="sub2q">%s</div>' % esc(sub))
            body.append('<ul class="b">%s</ul>'
                        % "".join("<li>%s</li>" % _rich(b) for b in points))
        if doctor:
            body.append('<div class="said"><div class="who">%s</div><p>«%s»</p></div>'
                        % (esc(said), with_terms(doctor)))
        body.append("</div>")
        out.append("".join(body))
        if number < len(items):
            out.append('<div class="qsep"></div>')
    return ('<!doctype html><html dir="ltr" lang="en"><head><meta charset="utf-8"><style>%s</style>'
            '</head><body class="en">%s%s</body></html>'
            % (_css(fonts), _head(title, subtitle, chips, fonts, logo), "".join(out)))



def images_html(title, sections, chips=None, fonts=None, logo=None):
    """The pictures of one lecture: numbered sections, sub-headings, figures in frames."""
    fonts = fonts or {}
    body = []
    for section in sections:
        if section.get("title"):
            body.append('<div class="band"><span class="n">%s</span><span class="t">%s</span></div>'
                        % (esc(section.get("number") or ""), esc(section["title"])))
        for group in section.get("groups") or []:
            if group.get("title"):
                body.append('<div class="sub2">%s</div>' % esc(group["title"]))
            figures = group.get("figures") or []
            for start in range(0, len(figures), 2):
                pair = figures[start:start + 2]
                cells = "".join(
                    '<td><div class="figbox"><img src="file://%s"><div class="cap">%s</div></div></td>'
                    % (os.path.abspath(f["path"]), esc(f.get("caption") or "")) for f in pair)
                if len(pair) == 1:
                    cells += "<td></td>"
                body.append('<table class="figs"><tr>%s</tr></table>' % cells)
    head = ""
    if logo and os.path.exists(logo):
        head = ('<div class="head"><table><tr><td><img class="logo" src="file://%s"></td>'
                '<td class="who">MEDSIA</td></tr></table></div>'
                % os.path.abspath(logo))
    chips_html = "".join('<span class="chip">%s</span>' % esc(c) for c in chips or [])
    return ('<!doctype html><html dir="ltr" lang="en"><head><meta charset="utf-8"><style>%s</style>'
            '</head><body>%s<div class="doc-title">%s</div><div class="doc-rule"></div>'
            '<div class="chips">%s</div>%s</body></html>'
            % (_css(fonts), head, esc(title), chips_html, "".join(body)))


def _pdf(html_text, out_path):
    import weasyprint
    doc = weasyprint.HTML(string=html_text).render()
    os.makedirs(os.path.dirname(os.path.abspath(out_path)) or ".", exist_ok=True)
    doc.write_pdf(out_path)
    return len(doc.pages)


def note_pdf(document, out_path, chips, subtitle="", unclear=None, fonts=None, logo=None):
    return _pdf(note_html(document, chips, subtitle, unclear, fonts, logo), out_path)


def verbatim_pdf(text, duration, out_path, title="Lecture transcript", subtitle="", chips=None,
                 fonts=None, logo=None, meta=None):
    return _pdf(verbatim_html(text, duration, title, subtitle, chips or [], fonts, logo, meta),
                out_path)


def questions_pdf(pairs, out_path, title="Important questions", subtitle="", chips=None,
                  fonts=None, logo=None, **kw):
    return _pdf(questions_html(pairs, title, subtitle, chips or [], fonts, logo, **kw), out_path)


def images_pdf(title, sections, out_path, chips=None, fonts=None, logo=None):
    return _pdf(images_html(title, sections, chips, fonts, logo), out_path)
