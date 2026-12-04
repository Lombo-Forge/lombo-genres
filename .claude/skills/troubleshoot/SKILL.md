---
name: troubleshoot
description: Diagnose LomboGenres problems from doctor output and logs. Use when the app fails to start, doctor shows FAIL, collections do not appear or look wrong, or a round is skipped.
---

# Troubleshoot LomboGenres

Start with `lombo-genres doctor`, then `lombo-genres plan`. The table of symptoms and fixes is in
`docs/troubleshooting.md`; the most common ones:

| You see | It means | Fix |
|---|---|---|
| `[FAIL] settings: LOMBO_GENRES_X ...` (exit 2) | A setting is missing or invalid. | Fix that variable in `.env`; recreate the container. |
| `Jellyfin reachable: ... <urlopen error>` | It cannot reach Jellyfin at that URL. | Inside a container use the compose service name or LAN address. |
| `API key accepted: ... HTTP 401` | Jellyfin refused the key. | Create a new key (Dashboard > API Keys). |
| `state file writable: ... not writable` | `/data` missing or not owned by uid 999. | `sudo chown 999 data` and mount it. |
| `skipped: ... down from ...` | Far fewer titles than last round. | Wait a round. If the library really shrank, remove `"last_total"` from the state file once. |
| Collections never appear | Mode is `preview`. | Set `LOMBO_GENRES_MODE=on`. |
| A collection of the user's own changed | It had exactly a genre's name, so it was adopted. | Rename it and remove that genre's line from the state file's `collections`; it is then made again. |

Never suggest deleting the state file while `remove` still has work to do: it is the list of what to delete.
Logs: `docker compose logs --tail 100 lombo-genres` (look for `[FAIL]`). When the user reports a bug, ask for
`doctor` and `plan` output with the key and webhook URL removed.
