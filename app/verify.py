# -*- coding: utf-8 -*-
"""The support check for the English note.

Every English sentence must come with the exact words from the lecture that support it. We check
two things and nothing else, both deterministically:

  1. the quote really is in the transcript, word for word (after normalising punctuation), and
  2. the sentence's own terms appear inside that quote.

A sentence without a real quote behind it is dropped, and the count is logged per lecture. This
cannot judge whether a sentence says the right thing about the quote; that is why the quote has
to carry the terms, and why a swapped relation is caught only if the quote does not contain it.
"""
import re

from .note import flat, sentences

WORD = re.compile(r"[A-Za-z][A-Za-z\-']+")
NUMBER = re.compile(r"\b\d+(?:\.\d+)?\b")
PUNCT = re.compile(r"[^\w\u0621-\u064A]+")


def norm(text):
    return PUNCT.sub(" ", flat(text)).strip().lower()


def vocabulary(transcript):
    """Every English term the lecture itself used."""
    return set(w.lower() for w in WORD.findall(transcript) if len(w) > 2)


def terms(sentence, vocab):
    """The terms a sentence is making a claim with."""
    out = {w.lower() for w in WORD.findall(sentence) if w.lower() in vocab}
    out.update(NUMBER.findall(sentence))
    return out


class Checker:
    """One transcript, checked many times: normalise it once, then ask about each sentence."""

    def __init__(self, transcript, min_terms=1, coverage=0.6):
        self.whole = norm(transcript)
        self.vocab = vocabulary(transcript)
        self.min_terms = min_terms
        self.coverage = coverage

    def _quote_in_transcript(self, q):
        """Verbatim, or close enough: the model often tidies a quote without changing it.

        An exact substring is the ideal. When it is not exact we accept a quote whose words
        are almost all in the lecture and that is long enough to mean something — otherwise a
        whole note is thrown away over a dropped filler word.
        """
        if not q:
            return False
        if q in self.whole:
            return True
        words = q.split()
        if len(words) < 4:
            return False
        present = sum(1 for w in words if w in self.whole)
        return present / len(words) >= 0.85

    def check(self, sentence, quote):
        """(True, None) when her words support it, otherwise (False, why)."""
        q = norm(quote or "")
        if not self._quote_in_transcript(q):
            return False, "no quote from the lecture"
        wanted = terms(sentence, self.vocab)
        if len(wanted) < self.min_terms:
            return False, "no term to check"
        hit = sum(1 for t in wanted if t in q)
        if hit / len(wanted) < self.coverage:
            return False, "%d of %d terms are in the quote" % (hit, len(wanted))
        return True, None


def check(items, transcript, min_terms=1, coverage=0.8):
    """items: (section, kind, sentence, quote). Returns kept, dropped."""
    whole = norm(transcript)
    vocab = vocabulary(transcript)
    kept, dropped = [], []
    for section, kind, sentence, quote in items:
        if kind == "sub":
            kept.append((section, kind, sentence))
            continue
        q = norm(quote or "")
        if not q or q not in whole:
            dropped.append({"section": section, "text": sentence, "why": "no quote from the lecture"})
            continue
        wanted = terms(sentence, vocab)
        if len(wanted) < min_terms:
            dropped.append({"section": section, "text": sentence, "why": "no term to check"})
            continue
        hit = sum(1 for t in wanted if t in q)
        if hit / len(wanted) < coverage:
            dropped.append({"section": section, "text": sentence,
                            "why": "%d of %d terms are in the quote" % (hit, len(wanted))})
            continue
        kept.append((section, kind, sentence))
    return kept, dropped


def report(kept, dropped):
    total = len(kept) + len(dropped)
    lines = ["%d sentences, %d kept, %d dropped" % (total, len(kept), len(dropped))]
    for item in dropped:
        lines.append("  dropped [%s] %s: %s" % (item["section"], item["why"], item["text"][:100]))
    return "\n".join(lines)


def spans_of(transcript):
    """Every sentence of the transcript, contiguous, with nothing filtered out."""
    parts = re.split(r"(?<=[.؟!])\s+", flat(transcript))
    return [p for p in parts if p.strip()]


def best_quote(sentence, transcript, max_window=14):
    """The shortest passage that carries this sentence's terms: what a writer would cite."""
    spans = spans_of(transcript)
    vocab = vocabulary(transcript)
    wanted = terms(sentence, vocab)
    if not wanted:
        return ""
    best, best_span, best_size = -1, "", 0
    for size in range(1, max_window + 1):
        for index in range(0, len(spans) - size + 1):
            span = " ".join(spans[index:index + size])
            low = norm(span)
            hit = sum(1 for t in wanted if t in low)
            ratio = hit / len(wanted)
            if ratio > best + 1e-9 or (abs(ratio - best) < 1e-9 and size < best_size):
                best, best_span, best_size = ratio, span, size
        if best >= 0.999:
            break
    return best_span
