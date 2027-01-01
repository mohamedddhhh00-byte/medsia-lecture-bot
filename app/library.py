# -*- coding: utf-8 -*-
"""Where the pictures come from: the college books the site already has, and the lecture's own deck.

The books live in the site's Supabase storage, indexed by `reference_books` (one row per book) and
`book_sections` (one row per topic, with the pages it covers). So "the pictures of the adrenal
gland" is a lookup: find the section whose title matches, take its pages, pull the figures out of
those pages, and read the caption printed under each one.

Nothing is taken from outside the student's own material: the book the site already licensed, or
the deck he sent with the recording.
"""
import hashlib
import json
import os
import re
import urllib.parse
import urllib.request

from . import slides

MAX_FIGURES = 14
STOP = {"the", "and", "of", "in", "for", "with", "from", "on", "to", "a", "an", "part",
        "lecture", "chapter", "محاضرة"}


class LibraryError(Exception):
    pass


def _get(url, key, timeout=60):
    req = urllib.request.Request(url, headers={"apikey": key, "Authorization": "Bearer " + key})
    with urllib.request.urlopen(req, timeout=timeout) as response:
        return response.read()


def _download(url, key, dest, timeout=300):
    req = urllib.request.Request(url, headers={"apikey": key, "Authorization": "Bearer " + key})
    os.makedirs(os.path.dirname(os.path.abspath(dest)) or ".", exist_ok=True)
    with urllib.request.urlopen(req, timeout=timeout) as response, open(dest, "wb") as handle:
        while True:
            chunk = response.read(256 * 1024)
            if not chunk:
                break
            handle.write(chunk)
    return dest


class Books:
    """The college books, read through the site's own index."""

    def __init__(self, url, key, cache_dir, log=None):
        self.url = (url or "").rstrip("/")
        self.key = key or ""
        self.cache_dir = cache_dir
        self.log = log or (lambda *a, **k: None)

    @property
    def ready(self):
        return bool(self.url and self.key)

    def _rest(self, table, query):
        endpoint = "%s/rest/v1/%s?%s" % (self.url, table, query)
        return json.loads(_get(endpoint, self.key).decode())

    def find(self, lecture, limit=6):
        """The sections whose title matches what the student typed, best match first."""
        words = [w for w in re.split(r"\W+", (lecture or "").lower())
                 if len(w) > 2 and w not in STOP]
        if not words:
            return []
        query = "select=module_slug,subject,title,page_from,page_to&limit=2000"
        rows = self._rest("book_sections", query)
        scored = []
        wanted = " ".join(words)
        for row in rows:
            title = (row.get("title") or "").lower()
            hit = sum(1 for w in words if w in title)
            if not hit:
                continue
            score = hit / len(words)
            # a title that is the query itself beats a longer title that merely contains it
            exact = 0 if wanted in title else 1
            scored.append((score, exact, abs(len(title) - len(wanted)), row))
        scored.sort(key=lambda row: (-row[0], row[1], row[2], row[3].get("page_from") or 0))
        return [row[3] for row in scored[:limit] if row[0] >= 0.4]

    def book_for(self, section):
        """The book row a section belongs to."""
        query = ("select=title,storage_path,page_offset&module_slug=eq.%s&subject=eq.%s&limit=1"
                 % (urllib.parse.quote(section["module_slug"]),
                    urllib.parse.quote(section["subject"])))
        rows = self._rest("reference_books", query)
        return rows[0] if rows else None

    def path_of(self, book):
        """The book's PDF on this machine, downloaded once and kept."""
        local = os.path.join(self.cache_dir, os.path.basename(book["storage_path"]))
        if os.path.exists(local) and os.path.getsize(local) > 1024:
            return local
        url = "%s/storage/v1/object/reference-books/%s" % (self.url, book["storage_path"])
        return _download(url, self.key, local)

    def figures(self, lecture, outdir, limit=MAX_FIGURES):
        """Figures for a lecture name, as the pictures document wants them."""
        sections = []
        total = 0
        for section in self.find(lecture):
            book = self.book_for(section)
            if not book:
                continue
            try:
                path = self.path_of(book)
            except Exception as exc:                  # noqa: BLE001
                self.log("book download failed (%s): %s" % (exc, book.get("title")))
                continue
            first = max(1, int(section.get("page_from") or 1))
            last = max(first, int(section.get("page_to") or first))
            figures = page_figures(path, first, last, outdir, book.get("title") or "",
                                   limit - total)
            if not figures:
                continue
            sections.append({"title": "%s · %s" % (section["subject"], section["title"]),
                             "groups": [{"title": "%s, pages %d–%d"
                                                  % (book.get("title") or "Book", first, last),
                                         "figures": figures}]})
            total += len(figures)
            if total >= limit:
                break
        return sections

    def figures_for(self, topic, outdir, limit=3):
        """The pictures of one topic: the best matching section's pages, pulled apart."""
        for section in self.find(topic, limit=3):
            book = self.book_for(section)
            if not book:
                continue
            try:
                path = self.path_of(book)
            except Exception as exc:                  # noqa: BLE001
                self.log("book download failed (%s): %s" % (exc, book.get("title")))
                continue
            first = max(1, int(section.get("page_from") or 1))
            last = max(first, int(section.get("page_to") or first))
            figures = page_figures(path, first, last, outdir, book.get("title") or "", limit)
            if figures:
                return figures
        return []


def caption_below(page, rect):
    """The line printed under a figure: the book's own caption, when there is one."""
    band = (rect.x0 - 20, rect.y1 + 2, rect.x1 + 20, rect.y1 + 58)
    best = None
    for block in page.get_text("blocks"):
        x0, y0, x1, y1, text = block[0], block[1], block[2], block[3], block[4]
        if not band[1] <= y0 <= band[3]:       # the line starts just under the picture
            continue
        if x1 < band[0] or x0 > band[2]:
            continue
        line = " ".join(text.split("\n")[0].split())
        if 12 <= len(line) <= 220 and (best is None or y0 < best[0]):
            best = (y0, line)
    if not best:
        return ""
    line = best[1]
    if len(line) > 110:
        cut = line[:110]
        stop = max(cut.rfind(". "), cut.rfind("; "))
        line = (cut[:stop + 1] if stop > 40 else cut).strip()
    return line


def page_figures(pdf_path, first, last, outdir, book_title, limit):
    """Pull the figures out of a range of book pages, with the caption under each."""
    import pymupdf
    os.makedirs(outdir, exist_ok=True)
    doc = pymupdf.open(pdf_path)
    out, seen = [], set()
    for number in range(first, min(last, doc.page_count) + 1):
        page = doc[number - 1]
        for info in page.get_images(full=True):
            if len(out) >= limit:
                return out
            try:
                raw = doc.extract_image(info[0])
            except Exception:                        # noqa: BLE001
                continue
            usable = slides._usable(raw["image"])     # same rules as a deck figure
            if not usable:
                continue
            digest = hashlib.sha1(usable["data"]).hexdigest()
            if digest in seen:
                continue                          # the same picture printed twice
            seen.add(digest)
            rects = page.get_image_rects(info[0])
            caption = caption_below(page, rects[0]) if rects else ""
            name = "book-%s-%d-%d.png" % (re.sub(r"\W+", "", book_title)[:18], number,
                                          len(out) + 1)
            path = os.path.join(outdir, name)
            with open(path, "wb") as handle:
                handle.write(usable["data"])
            out.append({"path": path,
                        "caption": caption or ("%s · page %d" % (book_title, number))})
    return out
