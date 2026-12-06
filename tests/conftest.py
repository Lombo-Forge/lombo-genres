"""A fake Jellyfin and a fake webhook on localhost, so tests need no real server.

The fake keeps titles by type and collections by id, records every write, and copies the real
server's quirks that matter here: a deleted collection answers 400, a collection is listed as
empty without a userId, and without CollapseBoxSetItems=false a franchise movie comes back as
its collection.
"""

import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import parse_qs, urlparse

import pytest


def movies(spec, prefix="m"):
    """{"Action": 4, ...} -> titles with one genre each."""
    out, n = [], 0
    for g, k in spec.items():
        for _ in range(k):
            n += 1
            out.append({"Id": f"{prefix}{n}", "Genres": [g]})
    return out


class Fake:
    def __init__(self):
        self.key = "good-key"
        self.titles = {"Movie": [], "Series": []}
        self.colls = {}  # id -> {"name", "ids"}
        self.users = [
            {"Id": "kid", "Name": "kid", "Policy": {}},
            {"Id": "admin1", "Name": "admin", "Policy": {"IsAdministrator": True}},
        ]
        self.requests = []
        self.writes = []
        self.member_reads = []
        self.n = 0
        self.fail_on = None  # an item type whose read answers 500
        self.die_after_create = False
        outer = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def _reply(self, code, payload=None):
                data = b"" if payload is None else json.dumps(payload).encode()
                self.send_response(code)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)

            def _parse(self):
                u = urlparse(self.path)
                return u.path, {k: v[0] for k, v in parse_qs(u.query).items()}

            def _authed(self):
                return self.headers.get("Authorization") == f'MediaBrowser Token="{outer.key}"'

            def do_GET(self):
                path, p = self._parse()
                outer.requests.append({"method": "GET", "path": path, "params": p})
                if path == "/System/Info/Public":
                    return self._reply(200, {"ServerName": "Fake", "Version": "0.0.0"})
                if not self._authed():
                    return self._reply(401, {})
                if path == "/System/Info":
                    return self._reply(200, {"ServerName": "Fake"})
                if path == "/Users":
                    return self._reply(200, outer.users)
                if path == "/Items":
                    return self._items(p)
                if path.startswith("/Users/") and "/Items/" in path:
                    c = outer.colls.get(path.rsplit("/", 1)[1])
                    if c is None:
                        return self._reply(400, {})
                    return self._reply(
                        200,
                        {
                            "Id": path.rsplit("/", 1)[1],
                            "Name": c["name"],
                            "ProviderIds": c.get("prov", {}),
                            "LockData": c.get("lock", False),
                        },
                    )
                return self._reply(404, {})

            def _page(self, items, p):
                s, n = int(p.get("StartIndex", 0)), int(p.get("Limit", 100000))
                return self._reply(200, {"Items": items[s : s + n], "TotalRecordCount": len(items)})

            def _items(self, p):
                if p.get("ParentId"):
                    outer.member_reads.append(p.get("userId"))
                    if p["ParentId"] not in outer.colls:  # Jellyfin 12 answers 400 for a deleted collection
                        return self._reply(400, {})
                    if not p.get("userId"):  # ...and lists a collection as empty without a user
                        return self._page([], p)
                    ids = sorted(outer.colls[p["ParentId"]]["ids"])
                    if p.get("CollapseBoxSetItems") != "false" or not p.get("IncludeItemTypes"):
                        return self._page([{"Id": "franchise-collection"}] + [{"Id": i} for i in ids[1:]], p)
                    return self._page([{"Id": i} for i in ids], p)
                if p.get("IncludeItemTypes") == "BoxSet":
                    return self._page([{"Id": i, "Name": c["name"]} for i, c in outer.colls.items()], p)
                if outer.fail_on == p.get("IncludeItemTypes"):
                    return self._reply(500, {})
                items = outer.titles.get(p.get("IncludeItemTypes"), [])
                if p.get("CollapseBoxSetItems") != "false":  # the default: franchise movies come back as one collection
                    items = [{"Id": "franchise-collection", "Genres": ["Action"]}, *items[1:]]
                return self._page(items, p)

            def do_POST(self):
                path, p = self._parse()
                body = self.rfile.read(int(self.headers.get("Content-Length", 0)))
                outer.requests.append({"method": "POST", "path": path, "params": p, "body": body})
                if path == "/hook":
                    return self._reply(204)
                if not self._authed():
                    return self._reply(401, {})
                outer.writes.append(("POST", path, p))
                ids = set(filter(None, p.get("ids", "").split(",")))
                if path == "/Collections":
                    outer.n += 1
                    cid = f"c{outer.n}"
                    outer.colls[cid] = {"name": p["name"], "ids": ids, "prov": {}, "lock": False}
                    if outer.die_after_create:
                        return self._reply(500, {})
                    return self._reply(200, {"Id": cid})
                cid = path.split("/")[2]
                if cid not in outer.colls:
                    return self._reply(400, {})
                if path.startswith("/Items/"):
                    item = json.loads(body)
                    outer.colls[cid]["prov"], outer.colls[cid]["lock"] = item["ProviderIds"], item["LockData"]
                    return self._reply(204)
                outer.colls[cid]["ids"] |= ids
                return self._reply(204)

            def do_DELETE(self):
                path, p = self._parse()
                outer.requests.append({"method": "DELETE", "path": path, "params": p})
                if not self._authed():
                    return self._reply(401, {})
                outer.writes.append(("DELETE", path, p))
                cid = path.split("/")[2]
                if cid not in outer.colls:
                    return self._reply(404 if path.startswith("/Items/") else 400, {})
                if path.startswith("/Collections/"):
                    outer.colls[cid]["ids"] -= set(p["ids"].split(","))
                else:
                    del outer.colls[cid]
                return self._reply(204)

        self.server = HTTPServer(("127.0.0.1", 0), Handler)
        self.url = f"http://127.0.0.1:{self.server.server_port}"
        threading.Thread(target=self.server.serve_forever, daemon=True).start()

    def by_name(self):
        return {c["name"]: c["ids"] for c in self.colls.values()}

    def hooks(self):
        return [r for r in self.requests if r["path"] == "/hook"]


@pytest.fixture
def fake():
    f = Fake()
    yield f
    f.server.shutdown()


@pytest.fixture
def env(fake, tmp_path):
    return {
        "LOMBO_GENRES_JELLYFIN_URL": fake.url,
        "LOMBO_GENRES_JELLYFIN_API_KEY": "good-key",
        "LOMBO_GENRES_MODE": "on",
        "LOMBO_GENRES_STATE_FILE": str(tmp_path / "state.json"),
    }
