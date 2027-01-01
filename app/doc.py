# -*- coding: utf-8 -*-
"""The document the renderer draws: chapters, topics, blocks.

One shape for all three modes, so the PDF code has one thing to draw:

    chapter (فصل)  ->  topic (موضوع)  ->  blocks: sub | bullet | important | mcq | table

`sub` is the third level (موضوع فرعي) and also acts as a heading inside its topic.
"""


class Document:
    def __init__(self, chapters=None, lang="en", title="", unclear=None, questions=None,
                 images_on=False):
        self.chapters = chapters or []
        self.lang = lang
        self.title = title or ""
        self.unclear = unclear or []
        self.questions = questions or []
        self.images_on = images_on

    @property
    def is_empty(self):
        return not any(t["blocks"] for c in self.chapters for t in c["topics"])

    @property
    def topics(self):
        return sum(len(c["topics"]) for c in self.chapters)

    def blocks(self):
        for chapter in self.chapters:
            for topic in chapter["topics"]:
                for block in topic["blocks"]:
                    yield block

    def images(self):
        for chapter in self.chapters:
            for topic in chapter["topics"]:
                for image in topic.get("images") or []:
                    yield image

    def add(self, chapter, topic, block):
        """Put a block in its place, creating the chapter and topic on the way.

        A chapter or topic that comes back later in the lecture is the same chapter: its blocks
        join the one already open, so the document reads in her order without repeats.
        """
        chapter = (chapter or "").strip()
        topic = (topic or "").strip()
        current = next((c for c in self.chapters if c["title"] == chapter), None)
        if current is None:
            current = {"title": chapter, "topics": []}
            self.chapters.append(current)
        place = next((t for t in current["topics"] if t["title"] == topic), None)
        if place is None:
            place = {"title": topic, "blocks": []}
            current["topics"].append(place)
        place["blocks"].append(block)


def from_note(note):
    """A note built the old way (sections of blocks) as a one-chapter document."""
    document = Document(lang=getattr(note, "lang", "ar"), title=getattr(note, "title", ""),
                        unclear=list(getattr(note, "unclear", []) or []),
                        questions=list(getattr(note, "questions", []) or []))
    for section in getattr(note, "sections", []) or []:
        topic = {"title": section.get("term") or "", "blocks": list(section.get("blocks") or [])}
        if section.get("images"):
            topic["images"] = section["images"]
        document.chapters.append({"title": "", "topics": [topic]})
    return document
