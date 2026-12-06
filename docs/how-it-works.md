# How it works

## Contents

- [Why collections](#why-collections)
- [One round](#one-round)
- [Which genres get a collection](#which-genres-get-a-collection)
- [TV genre names](#tv-genre-names)
- [Modes](#modes)
- [What it will not do](#what-it-will-not-do)
- [The state file](#the-state-file)
- [Limits](#limits)

## Why collections

Jellyfin's web page and phone apps can browse by genre, but many TV apps (Android TV, Fire TV, Apple TV,
Samsung, Roku and others) have no genre view. Every app lists **Collections**, though. LomboGenres keeps one
collection per genre there, movies and shows together (*Action*, *Comedy*, *Horror*), so on a TV people open
Collections and pick a genre. Inside, they can go to Movies or Shows when they want only one.

## One round

Every `LOMBO_GENRES_INTERVAL_SECONDS` (12 hours by default) it:

1. reads every movie and every show with its genres (a failure reading either one ends the round);
2. checks the answer can be trusted (see [What it will not do](#what-it-will-not-do));
3. works out which genres get a collection, and which titles belong in each;
4. reads the collections it made, and the collections that exist, as an administrator account (Jellyfin lists a
   collection as empty without a user);
5. creates, adopts, updates or deletes collections, or in `preview` only prints what it would do;
6. for each collection it made, clears any TMDb id Jellyfin stored on it and locks its metadata. Jellyfin's refresh
   can match a collection called *Action* to an unrelated TMDb collection, and the TMDb Box Sets plugin then deletes
   it as an "orphaned box set" after the next library scan. With no id and locked metadata it is left alone.

## Which genres get a collection

- A genre needs at least `LOMBO_GENRES_MIN_ITEMS` titles (3), movies and shows counted together.
- At most `LOMBO_GENRES_MAX` genres (40) get one: the biggest. Ties go by name.
- At most `LOMBO_GENRES_MAX_NEW` (25) new collections are made in one round; the rest follow next round.
- Titles added to a genre are added to its collection; titles that left it are taken out.
- A genre that falls below the minimum (or out of the biggest `MAX`) has its collection deleted. Only the
  collection: its movies and shows stay where they are.
- A collection someone deletes by hand is made again next round.
- Genre names longer than 60 characters are skipped.

## TV genre names

Show metadata often joins two movie genres into one. These are folded into the movie names, so a show lands in
the same collection as the movies:

| Show genre | Counts as |
|---|---|
| Action & Adventure | Action, Adventure |
| Sci-Fi & Fantasy | Science Fiction, Fantasy |
| War & Politics | War |
| Sci-Fi | Science Fiction |

## Modes

`LOMBO_GENRES_MODE`:

| Mode | What it does |
|---|---|
| `preview` (default) | Prints what it would do and changes nothing in Jellyfin. |
| `on` | Keeps the genre collections in line with the library. |
| `off` | Does nothing. Collections it made stay. |
| `remove` | Deletes only the collections it made, then has nothing left to do. |

`true`/`yes`/`1` mean `on`, `false`/`no`/`0` mean `off`; anything else stops the app at start-up.

## What it will not do

- **Touch a collection it did not make.** Only collections recorded in the state file are changed or deleted.
  Franchise collections, ones from other tools, ones you made yourself: all left alone.
- **Duplicate a collection.** If a collection already has exactly the wanted name but is not recorded (the state
  file was lost, or a round stopped half way), it is adopted and brought in line rather than made a second time.
  So naming your own collection exactly like a genre (for example *Comedy*) hands it over to LomboGenres.
- **Act on a doubtful answer.** Nothing is changed when Jellyfin cannot be read (movies or shows), answers with no
  titles at all, or returns less than half as many movies (or shows) as last round: a library that is mid-scan or
  whose disk is not mounted. If your library really did shrink that much, remove `"last_total"` from the state
  file once.
- **Delete media.** The only things it deletes are its own collections.

## The state file

`LOMBO_GENRES_STATE_FILE` (`/data/state.json`) is plain JSON:

```json
{"collections": {"Action": "<collection id>"}, "last_total": {"Movie": 412, "Series": 96}}
```

A collection is written down the moment Jellyfin hands back its id, before more titles are added to it. A missing
or damaged file means "start fresh": collections with the wanted names are adopted again. Mount `/data` so the
file survives a restart. `plan` never writes it; `run` in `preview` writes only `last_total`.

## Limits

- The order of the Collections row is Jellyfin's (usually by when each was made), not by genre, and a
  collection's picture is whatever Jellyfin picks.
- It reads all titles twice a day. On a very large library that is a few hundred requests; the interval can be
  longer.
- Two runs at once wait for each other (a lock file next to the state file).
