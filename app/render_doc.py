# -*- coding: utf-8 -*-
"""The PDF for all three modes: the medical note, the questions, the verbatim transcript.

One visual language: teal masthead, chapter bars, numbered topics, ❖ sub-topics, bullets,
IMPORTANT / MCQ POINT boxes, tables. Arabic content is RTL, English content is LTR, and a
Latin term inside an Arabic line keeps its own direction.
"""
import html
import os
import re

from .note import flat, sentences

ACCENT = "#0E7C7B"
ACCENT_DARK = "#0A5A59"
INK = "#16202A"
MUTED = "#5E6E72"
RULE = "#DDE7E7"
RED = "#C0392B"
RED_BG = "#FDF3F2"
TEAL_BG = "#EEF6F6"
CHIP_BG = "#DDF0EF"
BLOCK_WORDS = 100

LATIN = re.compile(r"([A-Za-z][A-Za-z0-9\-']*(?:\s+[A-Za-z][A-Za-z0-9\-']*)*)")


def esc(t):
    return html.escape(t or "", quote=False)


def with_terms(t):
    """Arabic sentence with the English terms in bold, and the space beside them kept.

    A Latin run inside an Arabic line has to be isolated: without it the renderer drops the
    space between the two scripts ("عنديtwo ovaries") and the line reads wrong.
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
@font-face { font-family: 'Naskh'; src: url('%(arabic)s') format('truetype'); }
@font-face { font-family: 'Sans'; src: url('%(sans)s') format('truetype'); }
@font-face { font-family: 'Sans'; font-weight: bold; src: url('%(sans_bold)s') format('truetype'); }
@page { size: A4; margin: 15mm 15mm 14mm 15mm;
        @bottom-center { content: counter(page) " / " counter(pages);
                         font-family: 'Sans'; font-size: 8pt; color: #93A3A3; direction: ltr; } }
html, body { margin: 0; padding: 0; }
body { font-family: 'Naskh'; font-size: 10.6pt; color: %(ink)s; line-height: 1.8;
       direction: %(dir)s; text-align: %(align)s; }
body.en { font-family: 'Sans'; font-size: 10pt; line-height: 1.6; }
b { font-family: 'Sans'; font-weight: bold; font-size: 9.4pt; color: %(ink)s; }
b.en { unicode-bidi: isolate; direction: ltr; }

.masthead { background: %(accent)s; color: #FFFFFF; padding: 13pt 14pt 11pt 14pt; }
.masthead .brand { font-family: 'Sans'; font-size: 8pt; letter-spacing: 1.6pt;
                   color: #BFE3E2; direction: ltr; text-align: left; }
.masthead h1 { font-family: 'Sans'; font-size: 18pt; font-weight: bold; margin: 3pt 0 2pt 0;
               letter-spacing: 0.2pt; direction: ltr; text-align: left; }
.masthead .ar { font-size: 10.5pt; color: #DDF0EF; direction: rtl; text-align: right; }
.masthead .meta { margin-top: 6pt; direction: ltr; text-align: left; }
.masthead .chip { font-family: 'Sans'; font-size: 8.2pt; color: #08302F; background: %(chip)s;
                  padding: 1.5pt 6pt; margin-left: 4pt; unicode-bidi: isolate; }

.chapter { background: %(accent_dark)s; color: #FFFFFF; padding: 7pt 10pt; margin: 16pt 0 8pt 0;
           page-break-after: avoid; }
.chapter .n { font-family: 'Sans'; font-size: 10pt; font-weight: bold; color: %(accent_dark)s;
              background: #FFFFFF; padding: 1pt 5pt; margin-%(start)s: 8pt; }
.chapter .t { font-family: 'Sans'; font-size: 13.5pt; font-weight: bold; }

.sec { background: %(accent)s; color: #FFFFFF; padding: 5pt 9pt; margin: 13pt 0 6pt 0;
       page-break-after: avoid; }
.sec .num { font-family: 'Sans'; font-size: 10.5pt; font-weight: bold; color: %(accent_dark)s;
            background: #FFFFFF; padding: 1pt 5pt; margin-%(start)s: 8pt; }
.sec .t { font-family: 'Sans'; font-size: 12.5pt; font-weight: bold; }

h3 { font-family: 'Sans'; font-size: 10.2pt; font-weight: bold; color: %(accent)s;
     margin: 9pt 0 3pt 0; page-break-after: avoid; }
h3 .dia { font-size: 9pt; }

ul { list-style: none; margin: 0 0 4pt 0; padding: 0; }
li { position: relative; padding-%(start)s: 13pt; margin-bottom: 2.5pt;
     page-break-inside: avoid; }
li:before { content: ""; position: absolute; %(start)s: 2pt; top: 7pt; width: 3.2pt;
            height: 3.2pt; background: %(accent)s; }

.box { padding: 6pt 9pt; margin: 6pt 0; page-break-inside: avoid; }
.box .tag { font-family: 'Sans'; font-size: 7.6pt; font-weight: bold; letter-spacing: 0.7pt;
            color: #FFFFFF; padding: 1.5pt 5pt; direction: ltr; }
.box p { margin: 3pt 0 0 0; }
.imp { background: %(red_bg)s; border-%(start)s: 3pt solid %(red)s; }
.imp .tag { background: %(red)s; }
.mcq { background: %(teal_bg)s; border-%(start)s: 3pt solid %(accent)s; }
.mcq .tag { background: %(accent)s; }

table.tbl { border-collapse: collapse; width: 100%%; margin: 7pt 0 9pt 0; font-size: 9.2pt;
            page-break-inside: avoid; }
table.tbl th { background: %(teal_bg)s; color: %(accent_dark)s; font-family: 'Sans';
               font-size: 8.8pt; font-weight: bold; text-align: %(align)s; padding: 4pt 6pt;
               border-bottom: 1.2pt solid %(accent)s; }
table.tbl td { padding: 4pt 6pt; border-bottom: 0.5pt solid %(rule)s; vertical-align: top; }
table.tbl tr:nth-child(even) td { background: #FAFCFC; }

.fig { margin: 9pt 0 11pt 0; page-break-inside: avoid; text-align: center; }
.fig img { max-width: 100%%; max-height: 92mm; border: 0.6pt solid %(rule)s; }
.fig figcaption { font-family: 'Sans'; font-size: 7.4pt; color: %(muted)s; margin-top: 2pt;
                  direction: ltr; }

.qa { border-%(start)s: 2.5pt solid %(accent)s; padding: 5pt 9pt; margin: 0 0 9pt 0;
      page-break-inside: avoid; }
.qa .q { font-weight: bold; color: %(accent_dark)s; }
.qa .a { color: #3B4750; margin-top: 2pt; }

.tblock { margin: 0 0 6pt 0; padding-%(start)s: 42pt; position: relative; }
.tblock .ts { position: absolute; %(start)s: 0; top: 4pt; font-family: 'Sans'; font-size: 7.8pt;
              color: #9AABAB; direction: ltr; }
.tblock p { margin: 0; }

.unclear { margin-top: 14pt; border-top: 0.7pt solid %(rule)s; padding-top: 7pt; }
.unclear h3 { color: %(muted)s; }
.unclear p { color: %(muted)s; font-size: 9.6pt; margin: 0; }
"""


def _css(fonts, lang):
    arabic = lang != "en"
    return CSS % dict(
        accent=ACCENT, accent_dark=ACCENT_DARK, ink=INK, muted=MUTED, rule=RULE,
        red=RED, red_bg=RED_BG, teal_bg=TEAL_BG, chip=CHIP_BG,
        dir="rtl" if arabic else "ltr", align="right" if arabic else "left",
        start="right" if arabic else "left",
        arabic="file://" + os.path.abspath(fonts["arabic"]),
        sans="file://" + os.path.abspath(fonts["sans"]),
        sans_bold="file://" + os.path.abspath(fonts["sans_bold"]))


def _masthead(title, subtitle, meta, lang):
    chips = "".join('<span class="chip">%s</span>' % esc(chip) for chip in meta)
    return ('<div class="masthead"><div class="brand">MEDSIA</div>'
            "<h1>%s</h1>%s<div class=\"meta\">%s</div></div>"
            % (esc(title), ('<div class="ar">%s</div>' % esc(subtitle)) if subtitle else "", chips))


def _blocks_html(blocks, lang, text_fn):
    out, bullets = [], []

    def flush():
        if bullets:
            out.append("<ul>%s</ul>" % "".join("<li>%s</li>" % b for b in bullets))
            del bullets[:]

    for block in blocks:
        kind = block.get("kind")
        if kind == "sub":
            flush()
            out.append('<h3><span class="dia">❖</span> %s</h3>' % esc(block["text"]))
        elif kind == "bullet":
            bullets.append(text_fn(block["text"]))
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
    out = []
    for image in images:
        out.append('<figure class="fig"><img src="file://%s"><figcaption>%s</figcaption></figure>'
                   % (os.path.abspath(image["path"]), esc(image.get("caption") or "")))
    return "".join(out)


def note_html(document, meta, subtitle="", unclear=None, fonts=None):
    fonts = fonts or {}
    lang = getattr(document, "lang", "en")
    text_fn = with_terms if lang != "en" else esc
    body = []
    chapter_no = 0
    for chapter in document.chapters:
        if chapter.get("title"):
            chapter_no += 1
            body.append('<div class="chapter"><span class="n">%02d</span> '
                        '<span class="t">%s</span></div>' % (chapter_no, esc(chapter["title"])))
        topic_no = 0
        for topic in chapter["topics"]:
            topic_no += 1
            body.append('<div class="sec"><span class="num">%02d</span> '
                        '<span class="t">%s</span></div>' % (topic_no, esc(topic["title"])))
            body.append(_blocks_html(topic.get("blocks") or [], lang, text_fn))
            body.append(_figures(topic.get("images") or []))
    unclear_html = ""
    if unclear:
        unclear_html = ('<div class="unclear"><h3>Not clear in the recording · اللي مش واضح</h3>'
                        "<p>%s</p></div>" % esc(" · ".join(unclear)))
    return ('<!doctype html><html dir="%s" lang="%s"><head><meta charset="utf-8">'
            "<style>%s</style></head><body class=\"%s\">%s%s%s</body></html>"
            % ("rtl" if lang != "en" else "ltr", "ar" if lang != "en" else "en",
               _css(fonts, lang), "" if lang != "en" else "en",
               _masthead(document.title or "Lecture Note", subtitle, meta, lang),
               "".join(body), unclear_html))


def verbatim_html(text, duration, title, subtitle, meta, fonts=None):
    fonts = fonts or {}
    blocks = "".join('<div class="tblock"><span class="ts">%s</span><p>%s</p></div>'
                     % (clock(at), with_terms(chunk)) for at, chunk in blocks_of(text, duration))
    return ('<!doctype html><html dir="rtl" lang="ar"><head><meta charset="utf-8">'
            "<style>%s</style></head><body>%s%s</body></html>"
            % (_css(fonts, "ar"), _masthead(title, subtitle, meta, "ar"), blocks))


def questions_html(pairs, title, subtitle, meta, fonts=None):
    fonts = fonts or {}
    qa = "".join('<div class="qa"><div class="q">%s</div><div class="a">%s</div></div>'
                 % (esc(q), esc(a)) for q, a in pairs)
    return ('<!doctype html><html dir="ltr" lang="en"><head><meta charset="utf-8">'
            "<style>%s</style></head><body class=\"en\">%s%s</body></html>"
            % (_css(fonts, "en"), _masthead(title, subtitle, meta, "en"), qa))


def _pdf(html_text, out_path):
    import weasyprint
    doc = weasyprint.HTML(string=html_text).render()
    os.makedirs(os.path.dirname(os.path.abspath(out_path)) or ".", exist_ok=True)
    doc.write_pdf(out_path)
    return len(doc.pages)


def note_pdf(document, out_path, meta, subtitle="", unclear=None, fonts=None):
    return _pdf(note_html(document, meta, subtitle, unclear, fonts), out_path)


def verbatim_pdf(text, duration, out_path, title="Lecture transcript", subtitle="",
                 meta=None, fonts=None):
    return _pdf(verbatim_html(text, duration, title, subtitle, meta or [], fonts), out_path)


def questions_pdf(pairs, out_path, title="Important questions", subtitle="", meta=None,
                  fonts=None):
    return _pdf(questions_html(pairs, title, subtitle, meta or [], fonts), out_path)
