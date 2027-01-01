# -*- coding: utf-8 -*-
"""Audio cleanup before transcription: the part a phone recording needs.

A lecture recorded on a phone in a hall carries room noise, a rumbling low end and a level
that swings. ffmpeg fixes all three without touching the words: a high-pass filter, a
spectral denoiser and EBU loudness normalisation. Gemini and Whisper both do better on the
cleaned file, and the clean file is what we keep for the whole job.
"""
import os
import subprocess

from app.groq import ffmpeg_bin


def clean(src, dst, log=None, level=None):
    """Write a cleaned mono 16 kHz copy of src to dst. Returns dst, or src if it failed."""
    log = log or (lambda *a, **k: None)
    ffmpeg = ffmpeg_bin()
    if not ffmpeg:
        return src
    # "fast" is the default because the free host has a tenth of a CPU: the spectral
    # denoiser (afftdn) alone took 28 s for a 34-minute recording on a normal machine,
    # which becomes minutes there. High-pass plus loudness is most of the benefit.
    level = (level or os.environ.get("AUDIO_CLEAN", "fast")).strip().lower()
    if level in ("0", "off", "no", "false"):
        return src
    chain = ["highpass=f=80", "loudnorm=I=-16:TP=-1.5:LRA=11"]
    if level in ("full", "max"):
        chain.insert(1, "afftdn=nf=-25")
    filters = ",".join(chain)
    cmd = [ffmpeg, "-v", "error", "-y", "-i", src,
           "-af", filters, "-ac", "1", "-ar", "16000", "-c:a", "aac", "-b:a", "64k", dst]
    try:
        subprocess.run(cmd, check=True, timeout=1800,
                       stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    except Exception as exc:                                  # noqa: BLE001
        log("audio cleanup failed (%s); using the original", exc)
        return src
    if not os.path.exists(dst) or os.path.getsize(dst) < 1024:
        return src
    return dst
