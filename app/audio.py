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


def clean(src, dst, log=None):
    """Write a cleaned mono 16 kHz copy of src to dst. Returns dst, or src if it failed."""
    log = log or (lambda *a, **k: None)
    ffmpeg = ffmpeg_bin()
    if not ffmpeg:
        return src
    filters = ",".join([
        "highpass=f=80",                 # room rumble and desk thumps
        "afftdn=nf=-25",                 # steady hall noise
        "loudnorm=I=-16:TP=-1.5:LRA=11",  # even level, nothing clipped
    ])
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
