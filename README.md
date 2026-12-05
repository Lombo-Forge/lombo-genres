<p align="center"><img src="assets/banner.svg" alt="LomboGenres" width="100%"></p>

<p align="center">
  <a href="LICENSE"><img alt="License: GPL-3.0" src="https://img.shields.io/github/license/Lombo-Forge/lombo-genres"></a>
  <a href="https://github.com/Lombo-Forge/lombo-genres/actions/workflows/ci.yml"><img alt="CI" src="https://img.shields.io/github/actions/workflow/status/Lombo-Forge/lombo-genres/ci.yml?branch=main&label=CI"></a>
  <a href="https://github.com/Lombo-Forge/lombo-genres/actions/workflows/codeql.yml"><img alt="CodeQL" src="https://img.shields.io/github/actions/workflow/status/Lombo-Forge/lombo-genres/codeql.yml?branch=main&label=CodeQL"></a>
  <a href="https://github.com/Lombo-Forge/lombo-genres/releases"><img alt="Release" src="https://img.shields.io/github/v/release/Lombo-Forge/lombo-genres?include_prereleases"></a>
  <img alt="Python 3.12+" src="https://img.shields.io/badge/python-3.12%2B-blue">
  <a href="https://ko-fi.com/datlombardo"><img alt="Support on Ko-fi" src="https://img.shields.io/badge/Ko--fi-support-FF5E5B?logo=ko-fi&logoColor=white"></a>
</p>

# LomboGenres

Keeps one Jellyfin collection per genre, movies and shows together, so TV apps that have no genre view can still browse by genre through Collections. No setup beyond a URL and a key.

```text
$ lombo-genres plan
mode: preview
read 412 movies and 96 shows; 23 genres have at least 3 titles
create Action (88 titles)
create Animation (31 titles)
update Comedy: +4 -1
delete Western (fewer than 3 titles now)
```

## Contents

- [Install in a minute](#install-in-a-minute)
- [Commands](#commands)
- [Settings](#settings)
- [What stays the same in 1.x](#what-stays-the-same-in-1x)
- [What is not verified](#what-is-not-verified)
- [FAQ](#faq)
- [Go further](#go-further)
- [Contributing and licence](#contributing-and-licence)

## Install in a minute

1. In Jellyfin, open Dashboard > API Keys and create a key for LomboGenres.
2. Copy `.env.example` to `.env` and fill in the URL and key.
3. Start it:
   ```sh
   mkdir data && sudo chown 999 data
   docker compose -f compose.example.yaml up -d
   docker compose -f compose.example.yaml exec lombo-genres lombo-genres doctor
   ```

It starts in `preview` mode and changes nothing. Run `lombo-genres plan` to see which collections it would make, then set `LOMBO_GENRES_MODE=on`. More in [docs/setup.md](docs/setup.md).

## Commands

| Command | What it does |
|---|---|
| `lombo-genres doctor` | Checks your settings, that Jellyfin answers with your key, that movies and shows can be read and that the state folder is writable. Exit code 1 if anything fails. |
| `lombo-genres plan` | Shows what the next round would do. Never changes or writes anything. |
| `lombo-genres run [--loop]` | One round (it changes Jellyfin only in mode `on` or `remove`). `--loop` repeats every `LOMBO_GENRES_INTERVAL_SECONDS`. |

How a round decides is in [docs/how-it-works.md](docs/how-it-works.md).

## Settings

Everything is an environment variable, listed with defaults in [.env.example](.env.example).

| Setting | Default | What it does |
|---|---|---|
| `LOMBO_GENRES_MODE` | `preview` | `preview` (print, change nothing), `on`, `off` (stop; collections stay), `remove` (delete only the collections it made). |
| `LOMBO_GENRES_MIN_ITEMS` | `3` | The smallest genre, movies and shows together, that gets a collection. |
| `LOMBO_GENRES_MAX` | `40` | The most genres that get one (the biggest). |
| `LOMBO_GENRES_MAX_NEW` | `25` | The most new collections in one round. |
| `LOMBO_GENRES_INTERVAL_SECONDS` | `43200` | Time between rounds with `--loop` (12 hours). |
| `LOMBO_GENRES_STATE_FILE` | `/data/state.json` | Which collections it made. Mount `/data`. |
| `LOMBO_GENRES_WEBHOOK_URL` | empty | Optional: a short message when a round changed something. |

## What stays the same in 1.x

The command names and their options, the `LOMBO_GENRES_*` setting names and what they mean will not change in 1.x. New commands, settings and fields can be added, and a new setting has a default that
keeps the old behaviour. Something that has to go is named in the release notes of the release before it is removed.
The safety rules will not loosen: only its own collections, never media, nothing on a doubtful answer.

## What is not verified

- **It has run against one throwaway Jellyfin 12.4** with a small made-up library (movies and shows with genres from
  `.nfo` files): creating, adding to, taking from, deleting, adopting, re-creating a collection deleted by hand, the
  shrink guard and `remove` were all checked there. It has not run on a library in use, nor on other Jellyfin versions.
- **What TV apps show** was not checked: the collections were read back through the API, not opened on a TV.
- **Very large libraries** (tens of thousands of titles) were only exercised by tests with a fake server.
- Webhook delivery was tested only against a fake receiver.

## FAQ

**Is it safe to try?** Yes. `preview` is the default and `plan` never changes anything.

**Will it touch my own collections?** No, unless one has exactly the name of a genre it manages (for example
*Comedy*): that one is adopted instead of making a second *Comedy*. Franchise collections are left alone.

**Will it delete movies or shows?** Never. It deletes only collections, and only its own.

**What about genres I do not want?** Raise `LOMBO_GENRES_MIN_ITEMS` or lower `LOMBO_GENRES_MAX`. There is no
per-genre list on purpose: zero setup.

**How do I get rid of it?** Set `LOMBO_GENRES_MODE=remove` and run once: it deletes the collections it made.

## Go further

The quick start above is the whole app; nothing here is needed to use it. When you want more:

- **Tune it:** every setting is in [Settings](#settings) and [.env.example](.env.example).
- **Change what it does:** open this repository in a coding agent and ask for the change; its `adapt` skill
  (`.claude/skills/adapt/`) keeps the safety checks in place. How the code is laid out: [docs/architecture.md](docs/architecture.md).
- **Wire it into a whole server**, next to the other Lombo-Forge apps, the way the author's is:
  [the map](https://github.com/Lombo-Forge/lombo/blob/main/docs/integrate.md).

## Contributing and licence

Contribution, security and conduct rules come from the [Lombo-Forge organisation](https://github.com/Lombo-Forge/.github). Licensed under [GPL-3.0](LICENSE). Credits are in [NOTICE.md](NOTICE.md). Not affiliated with or endorsed by the Jellyfin project.
