# -*- coding: utf-8 -*-
"""The pictures of a note, put under the topic they belong to.

The college book the site already has comes first; the lecture's own deck fills what the book
does not cover. Nothing is taken from anywhere else.
"""
import os


def attach(document, deck_path, outdir):
    """Put the deck's own figures under the topics they talk about. Returns how many."""
    from . import slides
    topics = [(chapter, topic) for chapter in document.chapters for topic in chapter["topics"]]
    pseudo = [{"term": topic["title"], "blocks": topic.get("blocks") or []} for _, topic in topics]
    items = slides.figures(slides.load(deck_path))
    chosen = slides.assign(items, pseudo)
    for pick in chosen:
        path = os.path.join(outdir, "fig-%s-%s.png" % (pick["section"] + 1, pick["slide"]))
        with open(path, "wb") as handle:
            handle.write(pick["data"])
        topics[pick["section"]][1].setdefault("images", []).append(
            {"path": path, "caption": "Slide %s · lecture deck" % pick["slide"]})
    return len(chosen)


def attach_books(document, books, outdir, per_topic=3, log=None):
    """Put the book's own figures under each topic. Returns how many were placed."""
    log = log or (lambda *a, **k: None)
    placed = 0
    for chapter in document.chapters:
        for topic in chapter["topics"]:
            if topic.get("images"):
                continue
            try:
                figures = books.figures_for(topic["title"], outdir, limit=per_topic)
            except Exception as exc:                      # noqa: BLE001
                log("book figures failed for %r (%s)" % (topic["title"], exc))
                continue
            if figures:
                topic["images"] = figures
                placed += len(figures)
    return placed
