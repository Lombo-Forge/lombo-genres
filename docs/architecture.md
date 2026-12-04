# How it is built

## Contents

- [The shape](#the-shape)
- [Contracts](#contracts)
- [What the commands print](#what-the-commands-print)
- [Safe by default](#safe-by-default)
- [Settings](#settings)
- [Adding a Jellyfin call](#adding-a-jellyfin-call)

## The shape

```
Jellyfin  <-->  jellyfin.py  <-->  sync.py  -->  core.py (decides)
                                      |
                 cli.py  -------------+-->  state.py (JSON file)
                    \-->  notify.py  -->  your webhook (optional)
```

`sync.py` reads Jellyfin, hands plain data to `core.py`, and carries out the answer. `core.py` never
touches the network, the disk or the clock.

## Contracts

| Module | Gets | Returns | Touches |
|---|---|---|---|
| `core.py` | Jellyfin items, recorded collections, member lists, the collections that exist | `by_genre()` `{genre: {ids}}`; `wanted()` the genres that get a collection; `check_counts()` a reason to skip or `None`; `decide()` a `Decision(actions, waiting)`; `remove_all()` delete actions | nothing |
| `jellyfin.py` | URL, key | titles of a type, users, collections, members (`None` when the collection is gone); create, add, remove, delete | network |
| `sync.py` | a `Jellyfin`, the state dict, a `save` callback, `Limits` | `Round(counts, actions, waiting, skipped)`; `apply()` carries the actions out | network; writes only through `save` |
| `state.py` | a path | `{"collections": {genre: id}, "last_total": {type: count}}`; a lock | one JSON file and its lock file |
| `notify.py` | url, text | nothing, or `NotifyError` | one webhook POST |
| `cli.py` | argv, environment | exit code | the only place that prints and sleeps |

An `Action` is `kind` (`create`, `adopt`, `update`, `delete`), `genre`, `collection_id` (empty for `create`),
and the title ids to `add` and to `drop`. `str(action)` is the line the commands print.

## What the commands print

`doctor`, one line per check, `[ ok ]` or `[FAIL]`; exit 1 on any failure:

```
[ ok ] Jellyfin reachable: MyServer 12.4.0
[ ok ] API key accepted: yes
[ ok ] user to read collections as: admin
[ ok ] titles readable: 412 movies, 96 shows
[ ok ] state file writable: /data/state.json
[ ok ] webhook: not set (alerts are skipped)
[ ok ] mode: preview (nothing is changed)
```

`plan` (never changes or writes anything) and `run` print the same lines; `run` in mode `on` carries them out:

```
mode: preview
read 412 movies and 96 shows; 23 genres have at least 3 titles
create Animation (31 titles)
adopt Comedy (collection 5f2c...)
update Comedy: +4 -1
delete Western (fewer than 3 titles now)
waiting: 2 new collections are over LOMBO_GENRES_MAX_NEW and follow next round
preview: nothing was changed. Set LOMBO_GENRES_MODE=on to apply.
```

With nothing to do the action lines are replaced by `Nothing to do.`. When the titles cannot be trusted:
`skipped: Jellyfin returned 3 Movie titles, down from 412: nothing changed`. Mode `off` prints
`mode: off: nothing to do`. Mode `remove` lists a `delete` line for every collection it made.

## Safe by default

- `LOMBO_GENRES_MODE` is `preview` until the person sets it to `on`. Preview changes nothing in Jellyfin.
- `plan` never changes anything and never writes the state file.
- Only collections recorded in the state file are ever changed or deleted. A collection with exactly the
  wanted name that is not recorded (the state file was lost, or a run died half way) is adopted, never duplicated.
- A collection is recorded the moment Jellyfin hands back its id, before any more titles are added to it.
- Nothing is changed when Jellyfin cannot be read (movies or shows), answers with no titles, or returns
  less than half as many titles of a type as the last round (a library that is mid-scan or unmounted).
- At most `MAX` genres, and at most `MAX_NEW` new collections in one round.
- Media is never deleted: only collections, and only its own.
- A bad setting stops the app at start-up and names the variable. In `--loop` mode a failed round is printed
  and the next one still runs. A second `run` while one is working waits, then gives up with a message.

## Settings

Every setting is an environment variable with the `LOMBO_GENRES_` prefix, validated in `config.py`:
`JELLYFIN_URL`, `JELLYFIN_API_KEY`, `MODE` (`preview`, `on`, `off`, `remove`), `MIN_ITEMS` (3), `MAX` (40),
`MAX_NEW` (25), `INTERVAL_SECONDS` (43200), `STATE_FILE` (`/data/state.json`), `WEBHOOK_URL` (empty).
To add one: read it in `config.py` with a clear error, add a line to `.env.example`, and add a test.

## Adding a Jellyfin call

Add a method to `Jellyfin` in `jellyfin.py`, the route to the fake in `tests/conftest.py`, and a test.
Check the call against a throwaway Jellyfin before relying on it.
