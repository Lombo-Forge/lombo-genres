# Security notes

## Contents

- [What it can change](#what-it-can-change)
- [What it trusts](#what-it-trusts)
- [The files it writes](#the-files-it-writes)
- [The key](#the-key)

## What it can change

Only Jellyfin collections, and only those recorded in its state file (plus any collection that has exactly the
name of a genre it manages, which it adopts). It creates collections, adds and removes movies and shows in them,
and deletes them. It never deletes, moves or edits a movie, show or file. It listens on no port.

## What it trusts

- **Jellyfin's answers.** A library that suddenly looks much smaller or empty is not trusted for that round.
- **The state file.** Whoever can edit it can point LomboGenres at another collection id, which it may then change
  or delete (mode `remove`). Keep `/data` writable only by the container user.
- **Collection names.** A collection named exactly like a managed genre is adopted. Anyone who can create
  collections in Jellyfin (administrators) can hand one over this way.

## The files it writes

`LOMBO_GENRES_STATE_FILE` (written to a temporary file and renamed into place), and a `.lock` file beside it.
The container runs as uid 999 with a read-only root file system; only `/data` is writable.

## The key

A Jellyfin API key has full administrator rights; Jellyfin has no narrower kind. Use one key for this app alone so
you can revoke it alone. It is read from the environment and never printed or logged.
