# Setup

## Contents

- [What you need](#what-you-need)
- [Steps](#steps)
- [Backing out](#backing-out)
- [Webhooks](#webhooks)
- [Running without Docker](#running-without-docker)

## What you need

- Jellyfin (tested with 12.4) with a movie and/or a show library, and an API key (Dashboard > API Keys).
- At least one administrator account in Jellyfin (it reads collections as that user; the wizard makes one).
- Optional: a webhook URL (Discord, Slack, or a bridge such as Apprise for ntfy, Gotify or email).

LomboGenres only needs to reach Jellyfin over HTTP. Put it on the same Docker network (see `compose.example.yaml`).

## Steps

1. Copy `.env.example` to `.env` and fill in the Jellyfin URL and key.
2. Make the data folder writable by the container user: `mkdir data && sudo chown 999 data`.
3. `docker compose -f compose.example.yaml up -d`.
4. `docker compose -f compose.example.yaml exec lombo-genres lombo-genres doctor` and fix every `[FAIL]`.
5. `... exec lombo-genres lombo-genres plan` to see which collections it would make. Nothing is changed.
6. Set `LOMBO_GENRES_MODE=on` and recreate the container (`docker compose up -d`). The first round runs at once,
   then every 12 hours.
7. On a TV app, open **Collections**: one per genre.

## Backing out

- `LOMBO_GENRES_MODE=off`: it stops; the collections stay as they are.
- `LOMBO_GENRES_MODE=remove`: it deletes only the collections it made (never a movie or show), then idles.
  Keep the state file until that has run: it is the list of what to delete.

## Webhooks

With `LOMBO_GENRES_WEBHOOK_URL` set, a round in mode `on` or `remove` that changed something posts a short
message listing the changes. The body is JSON with the text under `content` (Discord) and `text` (Slack).
Nothing is sent in `preview` or when nothing changed.

## Running without Docker

```sh
pip install .
export LOMBO_GENRES_JELLYFIN_URL=http://localhost:8096 LOMBO_GENRES_JELLYFIN_API_KEY=... \
       LOMBO_GENRES_STATE_FILE=$HOME/.local/state/lombo-genres/state.json
lombo-genres doctor && lombo-genres plan
```

Then run `lombo-genres run` from a timer (cron, systemd) or keep `lombo-genres run --loop` running.
