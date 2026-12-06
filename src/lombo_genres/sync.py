"""One round: read Jellyfin, ask core.py what to do, and (in mode `on`) do it.

Any JellyfinError while reading aborts the round before anything is changed: half a library would
look like "all the shows were removed".
"""

from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

from . import core
from .jellyfin import Jellyfin


@dataclass(frozen=True)
class Limits:
    min_items: int
    max_genres: int
    max_new: int


@dataclass
class Round:
    counts: dict[str, int] = field(default_factory=dict)
    genres: int = 0
    actions: list[core.Action] = field(default_factory=list)
    waiting: int = 0
    skipped: str = ""  # why nothing was decided, or empty


def prepare(jf: Jellyfin, state: dict[str, Any], mode: str, limits: Limits) -> Round:
    """Read and decide; changes nothing. Updates state["last_total"] in memory once the counts look sane."""
    recorded: dict[str, str] = state["collections"]
    if mode == "remove":
        return Round(actions=core.remove_all(recorded))
    items: list[dict[str, Any]] = []
    counts: dict[str, int] = {}
    for jtype in core.TYPES:
        batch = jf.titles(jtype)
        counts[jtype] = len(batch)
        items += batch
    problem = core.check_counts(counts, state["last_total"])
    if problem:
        return Round(counts, skipped=problem)
    state["last_total"] = counts
    want = core.wanted(core.by_genre(items), limits.min_items, limits.max_genres)
    viewer = str(jf.viewer()["Id"])
    existing = jf.collections()
    look_at = {recorded[g] for g in want if g in recorded} | {cid for cid, name in existing if name in want}
    members = {cid: jf.members(cid, viewer) for cid in sorted(look_at)}
    d = core.decide(want, recorded, members, existing, limits.max_new, limits.min_items)
    return Round(counts, len(want), d.actions, d.waiting)


def apply(jf: Jellyfin, actions: list[core.Action], state: dict[str, Any], save: Callable[[], None]) -> None:
    """Carry the actions out. A collection is recorded the moment it exists, so a failure part way can
    never leave one this app made but does not know about."""
    recorded: dict[str, str] = state["collections"]
    for a in actions:
        if a.kind == "create":
            first, *rest = core.chunks(a.add)
            recorded[a.genre] = jf.create(a.genre, first)
            save()
            for part in rest:
                jf.add(recorded[a.genre], part)
        elif a.kind == "adopt":
            recorded[a.genre] = a.collection_id
            save()
        elif a.kind == "update":
            for part in core.chunks(a.add):
                jf.add(a.collection_id, part)
            for part in core.chunks(a.drop):
                jf.remove(a.collection_id, part)
        else:
            jf.delete(a.collection_id)
            recorded.pop(a.genre, None)
            save()
    # Jellyfin may have linked a recorded collection to a TMDb collection (an older version, or its refresh
    # right after create); the TMDb Box Sets plugin would delete it. Only recorded collections are touched.
    if recorded:
        viewer = str(jf.viewer()["Id"])
        for cid in list(recorded.values()):
            jf.unlink(cid, viewer)
