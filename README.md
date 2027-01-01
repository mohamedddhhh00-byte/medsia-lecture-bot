# Medsia lecture bot

A student forwards a lecture recording on Telegram, chooses what he wants from it, and gets one
PDF back:

- **تفريغ طبي** — the lecture written out as a study note: chapters ← topics ← sub-topics, tables
  for comparisons and classifications, IMPORTANT / MCQ POINT boxes beside the point, figures from
  the lecture's own slides;
- **الأسئلة المهمة** — the points the doctor stressed, as the questions an examiner would ask,
  each answered in one of her sentences;
- **تفريغ حرفي** — the verbatim transcript with a time beside every block.

A fourth button, **صور على محاضرة**, takes a lecture name and returns its pictures: the figures are
pulled out of the college book the site already has (`book_sections` says which pages belong to
which topic) and laid out with the caption printed under each one.

Every PDF carries the recording's length, the word count and whether figures were on, and every
page carries the Medsia mark. The design is Medsia's own: the site's deep green and gold, Source
Serif for titles, Inter for Latin text, Noto Naskh for Arabic, the logo on the first page and
MEDSIA in the footer of every page.

Open to every student. No invite code, no sign-up, no approval step.

## How a recording moves through it

```
recording ─▶ "وصل الريكورد. تحب تطلع منه إيه؟" ─▶ [three buttons]
        ─▶ progress message ─▶ PDF ─▶ audio deleted
```

- One request at a time per student, `/cancel` stops it.
- Limits: 300 MB per file, 2 h 55 m per recording, a daily cap per student.
- A recording over 20 MB needs the local Bot API server; see **DEPLOY.md**.

## Deploy it (five lines)

```bash
git clone https://github.com/mohamedddhhh00-byte/medsia-lecture-bot && cd medsia-lecture-bot
cp .env.example .env     # token, Groq key, api_id + api_hash
docker compose -f deploy/docker-compose.yml up -d --build
docker compose -f deploy/docker-compose.yml logs -f bot   # until it says "listening"
# then open the bot on Telegram, press Start, send a recording, choose one of the three buttons
```

Any Docker host with a persistent disk works (1 GB RAM, 3 GB disk, always on). The container starts
the local Bot API server itself, which is what lets it take a 300 MB recording; without api_id and
api_hash it falls back to the cloud API's 20 MB. Details and the Fly.io variant: **DEPLOY.md**.

## Run it

```bash
python -m venv .venv && . .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env && $EDITOR .env      # two secrets: bot token, Groq key
set -a; . ./.env; set +a
python bot.py
```

Needs `ffmpeg` on PATH (splits long recordings) and the system libraries WeasyPrint draws
with (pango, cairo, gdk-pixbuf). The Dockerfile has both.

## What it does with a recording

1. Download it, read its length, refuse it politely if it is longer than the limit.
2. Cut it into pieces and transcribe each with Groq `whisper-large-v3`, editing one progress
   message as it goes.
3. Put English medical terms back in Latin script (`app/terms.py`): a transcriber that hears
   "ovary" can return it as "الأوفري". The map was harvested from the transcript the user
   approved, so it only replaces transliterations it already knows.
4. Build what he asked for. The note is written by the model and may not contain a single
   clinical sentence she did not say: every block arrives with a quote from the transcript, the
   quote has to be in the transcript word for word, and the block's own terms have to appear
   inside that quote (`app/verify.py`). A block that fails is dropped and counted in the log;
   table rows are checked one by one. If the model is down or out of free calls, the note falls
   back to her own sentences, so a student never sees a quota error and never reads text nobody
   said.
5. Render the PDF and send it.
6. Delete the audio and every temp file, whether the job worked or failed. A sweep every 30
   minutes removes anything a crash left behind.

The student is told once, in the welcome message, that the recording goes to a transcription
service, that it is deleted as soon as the PDF is made, and to check they are allowed to
share it. Nothing is logged about who sent what: the database holds a Telegram id, a day and
a counter.

## Tests

```bash
pip install pymupdf
python -m unittest discover -s tests -v
```

No network, no Telegram, no Groq calls. They cover: a stranger is served without a code; the
daily cap and the length cap; the audio is gone after success and after failure; the sweep;
nothing but a counter is stored; every stressed point is really in the transcript; an invented
sentence is dropped; a dead model still yields a note; the PDF is RTL Arabic.

## Layout

```
bot.py               polling, the job queue, limits, cleanup
app/config.py        every setting, from the environment only
app/telegram.py      Bot API client on the standard library
app/groq.py          transcription (with chunking and retries) and the chat call
app/note.py          the note: model path, extractive fallback, verbatim check
app/note2.py         paragraphs instead of fragments; the model may only group her sentences
app/doc.py           the document the PDF draws: chapters, topics, blocks
app/note_flow.py     the Arabic note: sections, subheads, bullets, boxes
app/note_en.py       part 2 in English: the model writes it, verify.py checks every sentence
app/verify.py        the support check: a real quote from her words, or the sentence is dropped
app/render_doc.py    the three PDFs: teal bars, chapters, topics, ❖ sub-topics, tables,
                     IMPORTANT / MCQ boxes, figures (Arabic RTL, English LTR)
app/figures.py       figures from the lecture's own deck, under the topic they belong to
app/library.py       the college books: which pages a lecture is on, and the figures in them
app/slides.py        figures from the lecture's own deck, logos and blanks dropped
app/terms.py         transliterated term -> Latin term, from the approved transcript
app/data/term_map.json  that map
app/render.py        the PDF, WeasyPrint, bundled Naskh font
app/messages_ar.py   every string a student reads, in one file
app/limits.py        the daily cap and the length cap
app/store.py         sqlite: a counter per student per day
assets/              Noto Naskh Arabic Regular + Bold
GUIDE-AR.md          the one-page Arabic guide
GUIDE-AR.pdf         the same, ready to read on a phone
docs/render_guide.py GUIDE-AR.md -> GUIDE-AR.pdf
```
