# -*- coding: utf-8 -*-
"""GUIDE-AR.md -> a one-page A4 PDF. Run: python docs/render_guide.py OUT.pdf"""
import html
import os
import re
import sys

import weasyprint

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CSS = """
@font-face{font-family:'N';src:url('file://%(root)s/assets/NotoNaskhArabic-Regular.ttf')}
@font-face{font-family:'N';font-weight:bold;
           src:url('file://%(root)s/assets/NotoNaskhArabic-Bold.ttf')}
@page{size:A4;margin:11mm 12mm}
body{direction:rtl;font-family:'N';font-size:9.3pt;line-height:1.55;color:#1c1c1c;margin:0}
h1{background:#1F1B24;color:#fff;font-size:14pt;margin:0 0 5pt;padding:7pt 9pt;text-align:center}
h2{color:#4B2A86;font-size:11pt;margin:9pt 0 3pt;border-bottom:1pt solid #ddd;padding-bottom:2pt}
p{margin:2pt 0}
b{color:#2B1A4D}
.n{direction:ltr;unicode-bidi:isolate}
code{direction:ltr;unicode-bidi:isolate;font-family:'N';background:#F3EFFA;padding:0 2pt;
     font-size:9pt}
pre{direction:ltr;text-align:left;background:#F7F6FA;border-right:2.5pt solid #4B2A86;
    padding:4pt 6pt;font-size:8.4pt;line-height:1.35;margin:3pt 0;white-space:pre-wrap}
hr{border:0;border-top:1pt dashed #bbb;margin:6pt 0}
"""


def to_html(md):
    out, in_code = [], False
    for line in md.split("\n"):
        if line.startswith("```"):
            in_code = not in_code
            out.append("</pre>" if not in_code else "<pre>")
            continue
        if in_code:
            out.append(html.escape(line))
            continue
        if line.startswith("# "):
            out.append("<h1>%s</h1>" % html.escape(line[2:]))
        elif line.startswith("## "):
            out.append("<h2>%s</h2>" % html.escape(line[3:]))
        elif line.strip() == "---":
            out.append("<hr>")
        elif line.strip():
            text = html.escape(line)
            text = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", text)
            text = re.sub(r"`(.+?)`", r"<code>\1</code>", text)
            text = re.sub(r"^(\d+)\. ", r'<span class="n">\1.</span> ', text)
            out.append("<p>%s</p>" % text)
        else:
            out.append("")
    return "\n".join(out)


def main(out_path):
    md = open(os.path.join(ROOT, "GUIDE-AR.md"), encoding="utf-8").read()
    doc = ('<!doctype html><html dir="rtl"><head><meta charset="utf-8"><style>%s</style>'
           "</head><body>%s</body></html>" % (CSS % {"root": ROOT}, to_html(md)))
    rendered = weasyprint.HTML(string=doc).render()
    rendered.write_pdf(out_path)
    print("%d page(s) -> %s" % (len(rendered.pages), out_path))


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "/tmp/guide.pdf")
