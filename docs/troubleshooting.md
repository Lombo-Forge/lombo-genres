# Troubleshooting

## Contents

- [Start with doctor](#start-with-doctor)
- [Common problems](#common-problems)
- [Reporting a bug](#reporting-a-bug)

## Start with doctor

`lombo-genres doctor` checks the settings, that Jellyfin answers, that the key is accepted, that there is a user to
read collections as, that movies and shows can be read, and that the state folder is writable. Each line says
what failed.

## Common problems

| You see | It means | Fix |
|---|---|---|
| `[FAIL] settings: LOMBO_GENRES_X ...` (exit 2) | A setting is missing or invalid. | Fix that variable in `.env`; recreate the container. |
| `Jellyfin reachable: ... <urlopen error>` | It cannot reach Jellyfin at that URL. | Inside a container, use the compose service name or the machine's LAN address, not `localhost`. |
| `API key accepted: GET /System/Info: HTTP 401` | Jellyfin refused the key. | Create a new key (Dashboard > API Keys). |
| `user to read collections as: no Jellyfin user ...` | Jellyfin has no user accounts. | Finish the setup wizard. |
| `state file writable: ... not writable` | `/data` is missing or owned by someone else. | `mkdir data && sudo chown 999 data`, and mount it at `/data`. |
| `skipped: Jellyfin returned no titles` | The libraries look empty. | Wait for the scan; check the library folders are mounted. |
| `skipped: ... down from ...` | Far fewer titles than last round (mid-scan or unmounted). | Usually fixes itself next round. If the library really shrank, remove `"last_total"` from the state file once. |
| `waiting: N new collections ...` | More new genres than `LOMBO_GENRES_MAX_NEW`. | Nothing: they follow next round. |
| Collections never appear | Mode is still `preview`. | `doctor` shows the mode. Set `LOMBO_GENRES_MODE=on`. |
| Two collections with the same genre name | One was made by someone else after LomboGenres recorded its own. | Delete the one you do not want; LomboGenres only manages the one in its state file. |
| A collection vanishes after a library scan and comes back next round | The TMDb Box Sets plugin deleted it as an orphan of a TMDb id Jellyfin stored on it. | Update to 1.0.4 or later: it clears that id and locks the collection every round. |
| `another run is still working` | A second `run` started while one was going. | Let the first finish. |

## Reporting a bug

Include `doctor` and `plan` output with the key and any webhook URL removed, and your Jellyfin version.
Logs: `docker compose logs --tail 100 lombo-genres`. In `--loop` mode a failed round is logged as `[FAIL]` and the
next one still runs.
