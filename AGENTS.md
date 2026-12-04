# AGENTS.md

Notes for an AI coding agent (or a person) working in this repo. `CLAUDE.md` pulls this file in.

## Contents

- [What this is](#what-this-is)
- [Layout](#layout)
- [Rules](#rules)
- [Test](#test)
- [Working efficiently](#working-efficiently)
- [Skills](#skills-claudeskills)

## What this is

LomboGenres is a small Python 3.12 program that runs beside a Jellyfin server and keeps one collection per genre
(movies and shows together), so TV apps without a genre view can browse by genre through Collections. It creates,
changes and **deletes collections**, so **never act on partial data and never touch a collection it did not record**.
Standard library only (add a dependency only when it clearly earns its place).

## Layout

| Path | What |
|---|---|
| `src/lombo_genres/core.py` | The decisions. Pure: no network, disk or clock. `by_genre()`, `wanted()`, `check_counts()`, `decide()`, `remove_all()`, `FOLD`. |
| `src/lombo_genres/jellyfin.py` | The Jellyfin client: titles, users, collections, members; create, add, remove, delete. |
| `src/lombo_genres/sync.py` | One round: `prepare()` reads and decides (changes nothing), `apply()` carries the actions out. |
| `src/lombo_genres/state.py` | The JSON state file (collections it made, last title counts) and its lock. |
| `src/lombo_genres/cli.py` | `doctor`, `plan`, `run`. The only place that prints or sleeps. |
| `src/lombo_genres/config.py` | Settings from `LOMBO_GENRES_*` environment variables. |
| `src/lombo_genres/notify.py` | Webhook alerts. |
| `tests/` | pytest, with a fake Jellyfin (collections included) and webhook in `conftest.py`. |
| `scripts/leak-check.sh` | Fails when private or personal strings appear. CI runs it. |
| `docs/` | One topic per file, each with a `## Contents` list. |

## Rules

- **Keep `core.py` pure.** If a rule needs data, pass it in. That is what makes it testable.
- **Safe by default.** `LOMBO_GENRES_MODE` defaults to `preview`. `plan` never changes or writes anything.
- **Keep every safety rule** (listed in `docs/how-it-works.md`, "What it will not do"): only recorded collections are
  changed or deleted; adopt by exact name, never duplicate; record a collection the moment it exists; change nothing
  when Jellyfin cannot be read, has no titles, or shows less than half last round's titles of a type; `MAX` and
  `MAX_NEW` caps; a 400 or 404 for a collection means it is gone. Each has a test in `tests/test_genres.py`.
- **A new setting** goes in `config.py` (validated, message names the variable), `.env.example`
  (a test keeps the two in sync), and `compose.example.yaml` if it needs passing through.
- **Fail with a message, not a traceback.** Wrap outside calls; the loop survives one bad round.
- **Never put private details in the repo:** real hostnames, IPs, webhook URLs, API keys, local
  paths. Use `jellyfin.example.com`, `/mnt/media`, `changeme`. `scripts/leak-check.sh` enforces it;
  patterns live in `scripts/leak-patterns.txt`.
- Plain language in docs and messages. Call a PC used for encoding a "main PC with a discrete
  graphics card". Never call anything "official" or imply the Jellyfin project made it.
- The Lombo look (every icon has the Lombo L) is in `docs/branding.md`.

## Test

```sh
pip install -e '.[dev]'
pre-commit install            # once: runs the checks below before every commit
pre-commit run --all-files    # ruff lint + format, strict mypy, file hygiene, leak check
pytest -q --cov               # tests with coverage (the gate is `fail_under` in pyproject.toml)
```

These are the same checks CI runs (one config: `.pre-commit-config.yaml` and `pyproject.toml`), so what passes
locally passes there. The tooling is the same in every Lombo-Forge repo: ruff for lint and format, strict mypy,
pytest. Do not loosen a rule to make a change pass; fix the code, or say why in a comment next to a narrow `noqa`.

Without Python installed: `docker run --rm -v "$PWD:/w" -w /w python:3.12-slim sh -c "pip install -q -e '.[dev]' && pytest -q"`.
Tests use a fake server; before claiming a Jellyfin behaviour works, check it against a throwaway
Jellyfin container, never someone's real server.

## Working efficiently

- Optional tools that live in your own profile, not in this repo. Skip any you do not have.
- Graphify: build the code-only graph with `graphify update .` (never `/graphify .`, which costs tokens) and run
  `graphify query "<question>"` before grepping. `graphify-out/` is generated and gitignored; INFERRED edges are guesses.
- Ponytail: the smallest change that fully solves the task. Keep diffs small and focused.

## Skills (`.claude/skills/`)

- `install-into-my-stack`: help a user put the app into their setup and run `doctor`.
- `troubleshoot`: read `doctor` output and logs.
- `adapt`: change the rules, thresholds or settings safely.
- `ship-a-change`, `release`: get a change into `main`; cut a release.
