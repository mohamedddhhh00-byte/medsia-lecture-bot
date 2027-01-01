# Deploying it, and the 300 MB question

## The limit, and why it is there

A bot on Telegram's **cloud** Bot API can download at most **20 MB** per file, whatever the
student sends. A lecture recording of 2–3 hours is 100–300 MB. So "send a 300 MB file to the bot"
cannot work on the cloud API, and no amount of bot code changes that.

The fix is a **local Bot API server**: Telegram's own `telegram-bot-api` binary, running on the
same machine as the bot. With `--local` it lifts the cap to 2000 MB and keeps the files on that
machine. The bot already supports it:

```
TELEGRAM_API_BASE=http://127.0.0.1:8081
TELEGRAM_FILES_BASE=http://127.0.0.1:8081/file
MAX_DOWNLOAD_MB=300
```

What it costs you: an **api_id** and **api_hash** from <https://my.telegram.org> → API development
tools. Free, one time, made with your own Telegram account (a phone number and the code Telegram
sends). Nothing else about the bot changes.

If you would rather not do that, the bot still works on the cloud API with `MAX_DOWNLOAD_MB=20`;
students would have to send a voice note or a compressed file under 20 MB. That is the only
alternative, and it is worse for a 3-hour lecture.

## What it costs

Fly.io, one always-on machine, Frankfurt, checked on 1 Jan 2027 from
<https://fly.io/docs/about/pricing/>:

| Item | Monthly |
| --- | --- |
| `shared-cpu-1x`, 1 GB RAM, running continuously | $7.73 |
| 3 GB volume for recordings and the Bot API server's files | $0.45 |
| **Total** | **about $8.2 (≈ 440 EGP)** |

A 512 MB machine is $4.14 with the same volume, but WeasyPrint and the Bot API server together
are not comfortable in 512 MB. 1 GB is the size this was built for.

## What the machine needs

- 1 GB RAM is comfortable: WeasyPrint (the PDF) and the Bot API server are the heavy parts.
- Disk: one lecture is up to 300 MB while it is being worked on, and the Bot API server keeps its
  own copy. 1 GB of disk covers a day of normal use, because both copies are deleted after the
  job (the bot's temp folder at once, the server's copy by the 30-minute sweep).
- ffmpeg, which the image installs: long recordings are cut into 10-minute pieces before
  transcription.

## Path A: one VPS, Docker Compose

```bash
git clone <this repo> && cd medsia-bot
cp .env.example .env      # token, Groq key, api_id, api_hash
docker compose -f deploy/docker-compose.yml up -d --build
```

That builds both the bot and the Bot API server (`deploy/bot-api.Dockerfile`, from Telegram's
source), puts them on one network, and keeps both running. The bot reaches the server at
`http://botapi:8081`.

## Path B: Fly.io, two processes on one machine

`fly.toml` already declares both processes:

```bash
fly secrets set TELEGRAM_BOT_TOKEN=... GROQ_API_KEY=... \
                TELEGRAM_API_ID=... TELEGRAM_API_HASH=...
fly deploy
```

The bot talks to the server over loopback (`127.0.0.1:8081`), which is why they must be in the
same machine. The image builds `telegram-bot-api` from source in its first stage, so the first
deploy takes several minutes.

## After the first start

1. Message the bot, press Start.
2. Send a short recording, choose "تفريغ طبي", and watch the progress message.
3. If the PDF arrives, the whole path works: Telegram → Bot API server → Groq → PDF → back.

## What is still open

- The local Bot API server has not been run from this repo yet: it needs a machine with internet
  and the api_id/api_hash, neither of which exists in the build environment.
- The figure step has only been tested on a synthetic deck; a real lecture deck is needed to
  check placement against real slides.
