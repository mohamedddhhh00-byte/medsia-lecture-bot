# -*- coding: utf-8 -*-
"""Figures from the lecture's own deck, put under the topic they belong to.

No deck, no pictures. Nothing is taken from anywhere else.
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
