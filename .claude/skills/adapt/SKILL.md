---
name: adapt
description: Change LomboGenres's rules, thresholds, settings or alerts without breaking it. Use when the user wants different behaviour (genre folding, caps, which genres qualify), a new setting, a new Jellyfin call or a different alert target.
---

# Adapt LomboGenres

1. **Change a rule** (which genres qualify, the caps, the order): edit `wanted()` or `decide()` in `core.py`. Write the
   test first in `tests/test_genres.py`, watch it fail, then change the code. Keep `core.py` free of network, disk and clock.
2. **Fold another TV genre name** into movie ones: add it to `FOLD` in `core.py`, a row in `docs/how-it-works.md`
   ("TV genre names") and a case in `test_tv_genre_names_fold_into_the_movie_ones`.
3. **Add a setting:** read and validate it in `config.py` (the error must name the variable), add a commented line to
   `.env.example` (a test keeps them in sync) and a bad-value case in `tests/test_app.py`.
4. **Add a Jellyfin call:** add a method to `jellyfin.py`, the route to the fake in `tests/conftest.py`, and a test.
   Confirm the call against a throwaway Jellyfin before relying on it.
5. **Run:** `pytest -q --cov` and `sh scripts/leak-check.sh`. Both must pass.
6. **Stay safe:** never weaken the rules in `AGENTS.md` ("Keep every safety rule"): `preview` stays the default, `plan`
   stays read-only, only recorded collections are changed or deleted, and a doubtful answer from Jellyfin changes nothing.
