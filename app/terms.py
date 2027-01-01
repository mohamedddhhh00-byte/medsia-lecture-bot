# -*- coding: utf-8 -*-
"""The term step: English medical terms come out in Latin script, her Arabic stays Arabic.

A transcriber that hears "ovary" can return it transliterated as "الأوفري". Students must see
"ovary". This map was harvested by aligning the transcript the user approved against the raw
speech, so it maps a known transliteration to the exact term that was printed. It only ever
replaces what it already knows: it invents nothing and rewrites nothing else.
"""
import json
import os
import re

_DIAC = re.compile(r"[\u064B-\u0652\u0653-\u0655\u0670]")
_TATWEEL = "\u0640"
_EDGE_PUNCT = "،؟!.,:;\"'()[]«»…-–—/\\|•\u2019\u2018"
_DEFAULT_PATH = os.path.join(os.path.dirname(__file__), "data", "term_map.json")


def normalise(word):
    """Fold a surface form to the form the map is keyed on."""
    w = _DIAC.sub("", word).replace(_TATWEEL, "")
    w = w.strip(_EDGE_PUNCT)
    w = re.sub("[أإآٱ]", "ا", w)
    w = re.sub("[ىئ]", "ي", w)
    w = re.sub("ة", "ه", w)
    return w.lower()


def _lead_punct(word):
    return word[:len(word) - len(word.lstrip(_EDGE_PUNCT))]


def _trail_punct(word):
    return word[len(word.rstrip(_EDGE_PUNCT)):]


class TermMap:
    def __init__(self, path=None):
        with open(path or _DEFAULT_PATH, encoding="utf-8") as f:
            data = json.load(f)
        self.terms = data["terms"]
        self.proclitics = data.get("proclitics", ["ال"])
        self.max_len = max((len(k.split()) for k in self.terms), default=1)

    def lookup(self, cores):
        key = " ".join(cores)
        if key in self.terms:
            return self.terms[key], None
        first = cores[0]
        for p in self.proclitics:
            if first.startswith(p) and len(first) > len(p):
                rest = first[len(p):]
                if not rest:
                    continue
                k2 = " ".join([rest] + cores[1:])
                if k2 in self.terms:
                    return self.terms[k2], p
        return None, None

    def apply(self, text):
        words = text.split()
        out = []
        i = 0
        n_words = len(words)
        while i < n_words:
            hit = False
            span = min(self.max_len, n_words - i)
            for n in range(span, 0, -1):
                chunk = words[i:i + n]
                cores = [normalise(w) for w in chunk]
                if not all(cores):
                    continue
                term, pro = self.lookup(cores)
                if term:
                    body = ((pro + " " if pro in ("\u0648", "\u0641") else pro + "\u0640 ") if pro else "") + term
                    out.append(_lead_punct(chunk[0]) + body + _trail_punct(chunk[-1]))
                    i += n
                    hit = True
                    break
            if not hit:
                out.append(words[i])
                i += 1
        return " ".join(out)


_default = None


def apply_terms(text, term_map=None):
    global _default
    if term_map is None:
        if _default is None:
            _default = TermMap()
        term_map = _default
    return term_map.apply(text)
