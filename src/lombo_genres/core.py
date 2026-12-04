"""The decisions. Pure: no network, no disk, no clock, so tests need no fakes.

One Jellyfin collection per genre, movies and shows together. A genre with at least MIN_ITEMS
titles gets one (the MAX biggest genres); TV genre names fold into the movie ones; a genre that
falls below the minimum loses its collection (the collection only, never media). Only collections
recorded in the state file are changed or deleted; one with exactly the wanted name that is not
recorded is adopted rather than duplicated.
"""

from collections.abc import Iterable
from dataclasses import dataclass, field
from typing import Any

TYPES = ("Movie", "Series")
CHUNK = 40  # ids per add/remove call (they travel in the URL)
SHRINK_GUARD = 0.5  # fewer than this share of last round's titles of a type = something is wrong
MAX_NAME = 60
# TV genres (TheTVDB/TMDB) that are two movie genres in one, or the same one by another name.
FOLD = {
    "Action & Adventure": ["Action", "Adventure"],
    "Sci-Fi & Fantasy": ["Science Fiction", "Fantasy"],
    "War & Politics": ["War"],
    "Sci-Fi": ["Science Fiction"],
}


@dataclass(frozen=True)
class Action:
    kind: str  # create | adopt | update | delete
    genre: str
    collection_id: str = ""
    add: frozenset[str] = field(default_factory=frozenset)
    drop: frozenset[str] = field(default_factory=frozenset)
    reason: str = ""

    def __str__(self) -> str:
        if self.kind == "create":
            return f"create {self.genre} ({len(self.add)} titles)"
        if self.kind == "adopt":
            return f"adopt {self.genre} (collection {self.collection_id})"
        if self.kind == "update":
            return f"update {self.genre}: +{len(self.add)} -{len(self.drop)}"
        return f"delete {self.genre} ({self.reason})"


@dataclass(frozen=True)
class Decision:
    actions: list[Action]
    waiting: int  # new collections held back by MAX_NEW


def chunks(ids: Iterable[str], n: int = CHUNK) -> list[list[str]]:
    s = sorted(ids)
    return [s[i : i + n] for i in range(0, len(s), n)]


def fold(genre: str) -> list[str]:
    g = str(genre).strip()
    return FOLD.get(g, [g])


def by_genre(items: list[dict[str, Any]]) -> dict[str, set[str]]:
    """Jellyfin items (each with "Id" and "Genres") -> {genre: {ids}}, TV genre names folded."""
    out: dict[str, set[str]] = {}
    for it in items:
        for raw in it.get("Genres") or []:
            for g in fold(raw):
                if g and len(g) <= MAX_NAME and it.get("Id"):
                    out.setdefault(g, set()).add(it["Id"])
    return out


def wanted(genre_map: dict[str, set[str]], minimum: int, biggest: int | None = None) -> dict[str, set[str]]:
    """Only the genres big enough to get a collection, and only the `biggest` N of them."""
    big = {g: ids for g, ids in genre_map.items() if len(ids) >= max(1, minimum)}
    if biggest is not None and len(big) > biggest:
        keep = sorted(big, key=lambda g: (-len(big[g]), g))[:biggest]
        big = {g: big[g] for g in keep}
    return big


def check_counts(counts: dict[str, int], last: dict[str, int], share: float = SHRINK_GUARD) -> str | None:
    """A reason not to trust this answer from Jellyfin, or None when it looks sane."""
    if not sum(counts.values()):
        return "Jellyfin returned no titles"
    for jtype, n in counts.items():
        before = last.get(jtype)
        if before and n < before * share:
            return (
                f"Jellyfin returned {n} {jtype} titles, down from {before} "
                '(if the library really shrank, remove "last_total" from the state file once)'
            )
    return None


def decide(
    want: dict[str, set[str]],
    recorded: dict[str, str],
    members: dict[str, set[str] | None],
    existing: list[tuple[str, str]],
    max_new: int,
    minimum: int,
) -> Decision:
    """What to do this round.

    want: genre -> title ids (from wanted()). recorded: genre -> collection id from the state file.
    members: collection id -> its title ids, None when the collection is gone. existing: every
    collection in Jellyfin as (id, name), used to adopt one with exactly the wanted name.
    """
    actions: list[Action] = []
    ours = set(recorded.values())
    made = waiting = 0
    for genre, ids in sorted(want.items()):
        coll_id = recorded.get(genre, "")
        have = members.get(coll_id) if coll_id else None
        if have is None:  # new, deleted by hand, or the record was lost
            found = next((cid for cid, name in existing if name == genre and cid not in ours), None)
            if found:
                actions.append(Action("adopt", genre, found))
                ours.add(found)
                coll_id, have = found, members.get(found) or set()
            else:
                if made >= max_new:
                    waiting += 1
                    continue
                actions.append(Action("create", genre, add=frozenset(ids)))
                made += 1
                continue
        add, drop = ids - have, have - ids
        if add or drop:
            actions.append(Action("update", genre, coll_id, frozenset(add), frozenset(drop)))
    for genre, coll_id in sorted(recorded.items()):
        if genre not in want:  # fell below the minimum, or the genre is gone
            actions.append(Action("delete", genre, coll_id, reason=f"fewer than {minimum} titles now"))
    return Decision(actions, waiting)


def remove_all(recorded: dict[str, str]) -> list[Action]:
    """Mode `remove`: delete only the collections this app made."""
    return [Action("delete", g, cid, reason="mode remove") for g, cid in sorted(recorded.items())]
