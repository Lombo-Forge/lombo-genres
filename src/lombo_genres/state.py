"""The small JSON file that remembers which collections this app made, and how many titles of each
type Jellyfin returned last round (for the shrink guard). A missing or damaged file means "start
fresh": collections with the wanted names are then adopted, never duplicated."""

import fcntl
import json
import os
import time
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import Any


class StateError(Exception):
    """The state file could not be written or locked."""


def empty() -> dict[str, Any]:
    return {"collections": {}, "last_total": {}}


def load(path: str) -> dict[str, Any]:
    try:
        data = json.loads(Path(path).read_text())
    except (OSError, ValueError):
        return empty()
    if not isinstance(data, dict):
        return empty()
    out = empty()
    for key in out:
        if isinstance(data.get(key), dict):
            out[key] = data[key]
    return out


def save(path: str, state: dict[str, Any]) -> None:
    tmp = path + ".tmp"
    try:
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        Path(tmp).write_text(json.dumps(state, indent=1, sort_keys=True))
        os.replace(tmp, path)
    except OSError as e:
        raise StateError(
            f"cannot write {path}: {e}. Mount a writable folder at /data or change LOMBO_GENRES_STATE_FILE."
        ) from e


@contextmanager
def locked(path: str, wait: float = 60.0) -> Iterator[None]:
    """An advisory lock next to the state file, so two runs never work at once. It goes away with the
    process, so a crash never leaves it stuck. Waits up to `wait` seconds."""
    lock = path + ".lock"
    try:
        Path(lock).parent.mkdir(parents=True, exist_ok=True)
        fd = os.open(lock, os.O_CREAT | os.O_RDWR, 0o600)
    except OSError as e:
        raise StateError(f"cannot take the lock {lock}: {e}. Mount a writable folder at /data.") from e
    try:
        deadline = time.monotonic() + wait
        while True:
            try:
                fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
                break
            except BlockingIOError:
                if time.monotonic() >= deadline:
                    raise StateError("another run is still working; try again later") from None
                time.sleep(0.05)
        yield
    finally:
        os.close(fd)
