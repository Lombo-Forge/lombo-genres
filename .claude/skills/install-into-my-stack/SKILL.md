---
name: install-into-my-stack
description: Help a user install LomboGenres next to their own Jellyfin server and verify it with doctor. Use when someone asks to set it up, install it, or add it to their compose file or server.
---

# Install LomboGenres into the user's stack

Ask, one question at a time, and use their answers (never assume a layout):

1. **How do you run Jellyfin?** Docker compose, a single `docker run`, or installed directly on the machine?
   - Compose: add the `lombo-genres` service from `compose.example.yaml` to their file and join Jellyfin's network, so the URL can be `http://<jellyfin service name>:8096`.
   - Docker run or direct install: use the machine's address and port instead, e.g. `http://192.0.2.10:8096` (use their real one, only in their own `.env`).
2. **Create an API key:** Jellyfin, Dashboard, API Keys, +. Name it after the app. One key per app.
3. **Do they already have collections named exactly like genres** (*Action*, *Comedy*)? Tell them those will be adopted
   and kept in line with the genre. Rename any they want to keep as they are.
4. **Optional alerts:** do they have a Discord, Slack or similar webhook? Leave `LOMBO_GENRES_WEBHOOK_URL` empty if not.
5. **Write `.env`** from `.env.example`. Keep `LOMBO_GENRES_MODE=preview`. `.env` is git-ignored; never print the key back.
6. **Data folder:** `mkdir data && sudo chown 999 data` next to the compose file.
7. **Start it and run the check:** `docker compose up -d`, then `docker compose exec lombo-genres lombo-genres doctor`. Every line must say `ok`.
8. **Show what it would do:** `lombo-genres plan`. Walk through the output with the user.
9. **Go live only when they say so:** set `LOMBO_GENRES_MODE=on`, recreate the container, and tell them where the logs are
   (`docker compose logs lombo-genres`) and how to back out (`off` keeps the collections, `remove` deletes only its own).

If `doctor` fails, read the `troubleshoot` skill.
