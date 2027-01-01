# -*- coding: utf-8 -*-
"""Transcribe the real anatomy recording with Groq, then build the three documents."""
import os, sys, json, time
ROOT = "/workspace/medsia-bot"
sys.path.insert(0, ROOT)
from app.groq import Groq, duration_of

KEY = open("/home/sandbox/.vault/groq-api-key-db96a8/password").read().strip()
AUDIO = "/workspace/lecture_bot/tests/fixtures/Anatomy-f8e523b7-1396fa42.m4a"
OUT = "/downloads/real_test"
os.makedirs(OUT, exist_ok=True)
TXT = os.path.join(OUT, "transcript.txt")

step = sys.argv[1] if len(sys.argv) > 1 else "all"
g = Groq(KEY)

if step in ("all", "transcribe"):
    if os.path.exists(TXT) and os.path.getsize(TXT) > 1000:
        print("transcript already there:", os.path.getsize(TXT), "bytes")
    else:
        t0 = time.time()
        dur = duration_of(AUDIO)
        print("duration %.1f s" % dur, flush=True)
        os.makedirs(os.path.join(OUT, "work"), exist_ok=True)
        text = g.transcribe(AUDIO, os.path.join(OUT, "work"), on_progress=lambda i, n: print("chunk", i, "/", n, flush=True))
        open(TXT, "w").write(text)
        print("words", len(text.split()), "secs", round(time.time() - t0, 1), flush=True)

if step in ("all", "docs"):
    from tools.run_lecture import run
    text = open(TXT).read()
    made = run(text, int(duration_of(AUDIO)), "Anatomy — Practical revision", OUT, g, pause=2, log=lambda m: print(m, flush=True))
    print("MADE", made)
