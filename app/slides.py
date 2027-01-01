# -*- coding: utf-8 -*-
"""Figures from the lecture's own slides.

The student may send the deck (PDF or PPTX) with the recording. We take the pictures that are
already inside the slides, not a screenshot of the slide, so the text the doctor typed over the
figure and the deck's logo stay behind. Nothing comes from outside the deck, and a deck with no
usable figure simply gives a note with no pictures.
"""
import hashlib
import io
import os
import re
import zipfile

MIN_W, MIN_H = 360, 260
MIN_STD = 14.0          # a blank or near-blank rectangle
LOGO_REPEAT = 0.4       # an image on most slides is furniture, not a figure


def _hash(data):
    return hashlib.sha1(data).hexdigest()[:16]


def _trim(png_bytes):
    """Cut the near-white margin a figure usually sits in, so it fills its box."""
    try:
        from PIL import Image
        img = Image.open(io.BytesIO(png_bytes)).convert("RGB")
        w, h = img.size
        px = img.load()
        def row_white(y):
            return sum(1 for x in range(0, w, 3) if min(px[x, y]) > 244) > (w // 3) * 0.9
        def col_white(x):
            return sum(1 for y in range(0, h, 3) if min(px[x, y]) > 244) > (h // 3) * 0.9
        top, bottom, left, right = 0, h - 1, 0, w - 1
        while top < bottom and row_white(top):
            top += 1
        while bottom > top and row_white(bottom):
            bottom -= 1
        while left < right and col_white(left):
            left += 1
        while right > left and col_white(right):
            right -= 1
        if (right - left) < w * 0.5 or (bottom - top) < h * 0.5:
            return png_bytes                      # trimming would eat the figure
        out = io.BytesIO()
        img.crop((left, top, right + 1, bottom + 1)).save(out, format="PNG")
        return out.getvalue()
    except Exception:                             # noqa: BLE001
        return png_bytes


def _usable(data):
    try:
        from PIL import Image, ImageStat
        img = Image.open(io.BytesIO(data)).convert("RGB")
        w, h = img.size
        if w < MIN_W or h < MIN_H:
            return None
        if w / h > 3.2 or h / w > 3.2:
            return None
        stat = ImageStat.Stat(img.convert("L"))
        if stat.stddev[0] < MIN_STD:
            return None
        return {"data": _trim(data), "w": w, "h": h}
    except Exception:                             # noqa: BLE001
        return None


def from_pdf(path):
    import pymupdf
    doc = pymupdf.open(path)
    slides = []
    for index, page in enumerate(doc, start=1):
        images = []
        for info in page.get_images(full=True):
            try:
                raw = doc.extract_image(info[0])
            except Exception:                     # noqa: BLE001
                continue
            if raw.get("image"):
                images.append(raw["image"])
        slides.append({"n": index, "text": page.get_text() or "", "raw": images})
    return slides


def from_pptx(path):
    slides = []
    with zipfile.ZipFile(path) as deck:
        names = set(deck.namelist())
        slide_names = sorted(
            (n for n in names if re.match(r"ppt/slides/slide\d+\.xml$", n)),
            key=lambda n: int(re.search(r"slide(\d+)\.xml", n).group(1)))
        for index, name in enumerate(slide_names, start=1):
            xml = deck.read(name).decode("utf-8", "ignore")
            text = " ".join(re.findall(r"<a:t>(.*?)</a:t>", xml))
            rels_name = name.replace("slides/", "slides/_rels/") + ".rels"
            images = []
            if rels_name in names:
                rels = deck.read(rels_name).decode("utf-8", "ignore")
                for target in re.findall(r'Target="\.\./(media/[^"]+)"', rels):
                    media = "ppt/" + target
                    if media in names:
                        images.append(deck.read(media))
            slides.append({"n": index, "text": text, "raw": images})
    return slides


def load(path):
    ext = os.path.splitext(path)[1].lower()
    if ext == ".pptx":
        return from_pptx(path)
    if ext in (".pdf", ".pptx"):
        return from_pdf(path)
    if ext == ".ppt":
        raise ValueError("the old .ppt format is not readable; save it as .pptx or PDF")
    return from_pdf(path)


def figures(slides):
    """The pictures worth putting in a note, with the slide each came from."""
    counts = {}
    for slide in slides:
        for data in slide["raw"]:
            key = _hash(data)
            counts[key] = counts.get(key, 0) + 1
    limit = max(2, int(len(slides) * LOGO_REPEAT))
    out, seen = [], set()
    for slide in slides:
        for data in slide["raw"]:
            key = _hash(data)
            if key in seen or counts[key] > limit:
                continue
            good = _usable(data)
            if not good:
                continue
            seen.add(key)
            out.append({"slide": slide["n"], "text": slide["text"], "data": good["data"],
                        "key": key})
    return out


def assign(items, sections, per_section=2, total=10):
    """Put each figure in the section whose term its slide talks about."""
    chosen = []
    for index, section in enumerate(sections):
        terms = [section["term"]] + [b["text"] for b in section["blocks"] if b["kind"] == "sub"]
        terms = [t for t in terms if t and t.lower() != "introduction"]
        picked = 0
        for item in items:
            if picked >= per_section or len(chosen) >= total:
                break
            if item.get("used"):
                continue
            low = item["text"].lower()
            if any(t.lower() in low for t in terms):
                item["used"] = True
                chosen.append({"section": index, "slide": item["slide"], "data": item["data"]})
                picked += 1
    return chosen
