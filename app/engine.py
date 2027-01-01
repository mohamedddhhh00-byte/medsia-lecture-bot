# -*- coding: utf-8 -*-
"""One engine the bot talks to: Gemini first, Groq when Gemini cannot.

The decision from the owner: Gemini transcribes and writes, Groq is the fallback. Both
classes expose the same two calls the bot uses (transcribe, chat_json), so the bot does
not care which one answered — but every fallback is logged, because a silent downgrade
would show up as a worse PDF with no explanation.
"""
import logging
import time

from app.gemini import Gemini, GeminiError
from app.groq import Groq, GroqError

log = logging.getLogger(__name__)

TRANSCRIBE_PROMPT = (
    "فرّغ هذا التسجيل حرفيًا بالعربي المصري كما هو، من غير تلخيص ومن غير حذف. "
    "اكتب المصطلحات الطبية بالإنجليزي كما تُنطق (مثال: ovary, uterus, fallopian tube, "
    "broad ligament, lateral pelvic wall, ovarian fossa, ureter, perineum). "
    "اكتب نص التفريغ فقط.")


class Engine:
    def __init__(self, config, log_=None):
        self.log = log_ or log
        self.gemini = None
        self.groq = None
        gemini_keys = getattr(config, "gemini_keys", None) or [getattr(config, "gemini_key", "")]
        gemini_keys = [k for k in gemini_keys if k]
        if gemini_keys:
            self.gemini = Gemini(gemini_keys, model=getattr(config, "gemini_model", "gemini-3-flash-preview"))
        if getattr(config, "groq_key", ""):
            self.groq = Groq(config.groq_key, base=config.groq_base,
                             whisper_model=config.transcribe_model, chat_model=config.chat_model)

    # -- transcription ---------------------------------------------------
    def transcribe(self, path, workdir, chunk_seconds=None, on_progress=None):
        if self.gemini is not None:
            for attempt in range(2):
                try:
                    return self.gemini.transcribe(path, workdir, on_progress=on_progress,
                                                  prompt=TRANSCRIBE_PROMPT)
                except Exception as exc:                        # noqa: BLE001
                    quota = getattr(exc, "status", None) == 429 or "429" in str(exc)
                    if quota and attempt == 0 and getattr(self.gemini, "key_count", 1) == 1:
                        # Five requests a minute for the whole project: wait out the minute
                        # rather than dropping to the weaker engine for the whole lecture.
                        self.log.info("gemini quota is spent; waiting a minute and trying again")
                        time.sleep(65)
                        continue
                    self.log.warning("gemini transcription failed (%s); falling back to groq", exc)
                    break
        if self.groq is None:
            raise GeminiError("no engine could transcribe: Gemini failed and there is no Groq key")
        return self.groq.transcribe(path, workdir, chunk_seconds=chunk_seconds or 600,
                                    on_progress=on_progress)

    # -- writing ---------------------------------------------------------
    def chat_json(self, system, user, attempts=3, max_tokens=1500):
        if self.gemini is not None:
            try:
                return self.gemini.chat_json(system, user, attempts=attempts,
                                             max_tokens=max(max_tokens, 32000))   # a whole note in one answer
            except Exception as exc:                            # noqa: BLE001
                self.log.warning("gemini writing failed (%s); falling back to groq", exc)
        if self.groq is None:
            raise GroqError("no engine could write: Gemini failed and there is no Groq key")
        return self.groq.chat_json(system, user, attempts=attempts, max_tokens=max_tokens)

    # -- what the bot asks the engine about itself -----------------------
    @property
    def whisper_model(self):
        return self.groq.whisper_model if self.groq else "gemini"

    @property
    def chat_model(self):
        return self.gemini.model if self.gemini else (self.groq.chat_model if self.groq else "")
