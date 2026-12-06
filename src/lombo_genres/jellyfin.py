"""A small Jellyfin client, standard library only.

Authentication uses an API key (Jellyfin: Dashboard > API Keys) in the Authorization header.
Every failure becomes a JellyfinError with a short message (and the HTTP status, when there is one),
so callers print it instead of crashing.
"""

import json
import urllib.error
import urllib.parse
import urllib.request
from typing import Any, cast

PAGE = 500  # items per request


class JellyfinError(Exception):
    """A request failed. The message names the path and the reason."""

    def __init__(self, message: str, status: int | None = None):
        super().__init__(message)
        self.status = status


def gone(e: JellyfinError) -> bool:
    """Jellyfin 12 answers 400 (not 404) for a collection that no longer exists."""
    return e.status in (400, 404)


class Jellyfin:
    def __init__(self, base_url: str, api_key: str, timeout: float = 30):
        self.base = base_url.rstrip("/")
        self.key = api_key
        self.timeout = timeout

    def _call(
        self,
        method: str,
        path: str,
        params: dict[str, Any] | None = None,
        auth: bool = True,
        body: dict[str, Any] | None = None,
    ) -> Any:
        url = self.base + path + ("?" + urllib.parse.urlencode(params) if params else "")
        # S310 is silenced here and below: config.py only accepts http(s) URLs.
        data = json.dumps(body).encode() if body is not None else (b"" if method == "POST" else None)
        req = urllib.request.Request(url, method=method, data=data)  # noqa: S310
        if body is not None:
            req.add_header("Content-Type", "application/json")
        if auth:
            req.add_header("Authorization", f'MediaBrowser Token="{self.key}"')
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as resp:  # noqa: S310
                raw = resp.read()
        except urllib.error.HTTPError as e:
            raise JellyfinError(f"{method} {path}: HTTP {e.code}", e.code) from e
        except (urllib.error.URLError, OSError) as e:
            raise JellyfinError(f"{method} {path}: {e}") from e
        try:
            return json.loads(raw) if raw.strip() else None
        except ValueError as e:
            raise JellyfinError(f"{method} {path}: not JSON") from e

    def _items(self, params: dict[str, Any]) -> list[dict[str, Any]]:
        """Every page of /Items for these filters."""
        items: list[dict[str, Any]] = []
        while True:
            page = self._call("GET", "/Items", {**params, "StartIndex": len(items), "Limit": PAGE}) or {}
            batch = page.get("Items") or []
            items += batch
            if not batch or len(items) >= int(page.get("TotalRecordCount") or 0):
                return items

    def public_info(self) -> dict[str, Any]:
        """Server name and version. Needs no key, so it tells 'unreachable' apart from 'bad key'."""
        return cast(dict[str, Any], self._call("GET", "/System/Info/Public", auth=False))

    def info(self) -> dict[str, Any]:
        """Needs a valid key."""
        return cast(dict[str, Any], self._call("GET", "/System/Info"))

    def titles(self, jtype: str) -> list[dict[str, Any]]:
        """Every Movie or Series with its genres.

        CollapseBoxSetItems=false: by default Jellyfin returns a franchise's collection in place of its
        movies, which would put collections, not movies, into the genre collections.
        """
        return self._items(
            {"IncludeItemTypes": jtype, "Recursive": "true", "Fields": "Genres", "CollapseBoxSetItems": "false"}
        )

    def viewer(self) -> dict[str, Any]:
        """A user to read collections as (an administrator first): without one Jellyfin lists a collection as empty."""
        users = cast(list[dict[str, Any]], self._call("GET", "/Users") or [])
        admins = [u for u in users if (u.get("Policy") or {}).get("IsAdministrator")]
        pick = (admins or users or [{}])[0]
        if not pick.get("Id"):
            raise JellyfinError("no Jellyfin user to read the collections as")
        return pick

    def collections(self) -> list[tuple[str, str]]:
        """Every collection as (id, name)."""
        return [
            (i["Id"], i.get("Name") or "") for i in self._items({"IncludeItemTypes": "BoxSet", "Recursive": "true"})
        ]

    def members(self, coll_id: str, viewer: str) -> set[str] | None:
        """The movie and show ids in a collection, or None if the collection is gone.

        ParentId + userId + the two item types + CollapseBoxSetItems=false lists exactly the members
        (without userId it is empty; with Recursive it also lists episodes and seasons).
        """
        try:
            items = self._items(
                {
                    "ParentId": coll_id,
                    "userId": viewer,
                    "IncludeItemTypes": "Movie,Series",
                    "CollapseBoxSetItems": "false",
                }
            )
        except JellyfinError as e:
            if gone(e):
                return None
            raise
        return {i["Id"] for i in items}

    def create(self, name: str, ids: list[str]) -> str:
        made = self._call("POST", "/Collections", {"name": name, "ids": ",".join(ids)}) or {}
        if not made.get("Id"):
            raise JellyfinError(f"Jellyfin made no id for the collection {name!r}")
        return str(made["Id"])

    def add(self, coll_id: str, ids: list[str]) -> None:
        self._call("POST", f"/Collections/{coll_id}/Items", {"ids": ",".join(ids)})

    def remove(self, coll_id: str, ids: list[str]) -> None:
        self._call("DELETE", f"/Collections/{coll_id}/Items", {"ids": ",".join(ids)})

    def delete(self, coll_id: str) -> None:
        """Delete a collection (only the collection: its movies and shows stay). Already gone is fine."""
        try:
            self._call("DELETE", f"/Items/{coll_id}")
        except JellyfinError as e:
            if not gone(e):
                raise

    def unlink(self, coll_id: str, viewer: str) -> bool:
        """Clear a collection's provider ids and lock its metadata. True if it changed, False if already so or gone.

        Jellyfin's metadata refresh matches a collection named "Action" to an unrelated TMDb collection and
        stores its id; the TMDb Box Sets plugin then deletes the collection as an orphan of that id.
        """
        try:
            item = self._call("GET", f"/Users/{viewer}/Items/{coll_id}")
            if not item or (not item.get("ProviderIds") and item.get("LockData")):
                return False
            item["ProviderIds"] = {}
            item["LockData"] = True
            self._call("POST", f"/Items/{coll_id}", body=item)
        except JellyfinError as e:
            if gone(e):
                return False
            raise
        return True
