"""Command line: doctor, plan, run. Talks to the outside world; core.py decides.

lombo-genres doctor        check the settings, Jellyfin and the state file; exit 1 on any failure
lombo-genres plan          show what would happen; changes nothing, ever
lombo-genres run [--loop]  do it (changes Jellyfin only in MODE=on or remove); --loop repeats every INTERVAL_SECONDS
"""

import argparse
import os
import sys
import time
from collections.abc import Callable
from pathlib import Path

from . import __version__, notify, state, sync
from .config import Config, ConfigError, from_env
from .jellyfin import Jellyfin, JellyfinError


def _jf(cfg: Config) -> Jellyfin:
    return Jellyfin(cfg.jellyfin_url, cfg.jellyfin_api_key)


def _limits(cfg: Config) -> sync.Limits:
    return sync.Limits(cfg.min_items, cfg.max_genres, cfg.max_new)


def doctor(cfg: Config) -> int:
    jf = _jf(cfg)
    ok = True

    def reachable() -> str:
        info = jf.public_info()
        return f"{info.get('ServerName')} {info.get('Version')}"

    def key_accepted() -> str:
        jf.info()
        return "yes"

    def viewer() -> str:
        return str(jf.viewer().get("Name"))

    def titles() -> str:
        return f"{len(jf.titles('Movie'))} movies, {len(jf.titles('Series'))} shows"

    def writable() -> str:
        folder = Path(cfg.state_file).parent
        if not (folder.is_dir() and os.access(folder, os.W_OK)):
            raise state.StateError(f"{folder} is not writable (mount a writable folder at /data)")
        return cfg.state_file

    checks: list[tuple[str, Callable[[], str]]] = [
        ("Jellyfin reachable", reachable),
        ("API key accepted", key_accepted),
        ("user to read collections as", viewer),
        ("titles readable", titles),
        ("state file writable", writable),
    ]
    for label, check in checks:
        try:
            print(f"[ ok ] {label}: {check()}")
        except (JellyfinError, state.StateError) as e:
            print(f"[FAIL] {label}: {e}")
            ok = False
    print(f"[ ok ] webhook: {'set' if cfg.webhook_url else 'not set (alerts are skipped)'}")
    hint = {"preview": "preview (nothing is changed)", "off": "off (nothing is done)"}
    print(f"[ ok ] mode: {hint.get(cfg.mode, cfg.mode)}")
    return 0 if ok else 1


def _report(cfg: Config, r: sync.Round) -> list[str]:
    lines = [f"mode: {cfg.mode}"]
    if r.counts:
        lines.append(
            f"read {r.counts.get('Movie', 0)} movies and {r.counts.get('Series', 0)} shows"
            + ("" if r.skipped else f"; {r.genres} genres have at least {cfg.min_items} titles")
        )
    if r.skipped:
        return [*lines, f"skipped: {r.skipped}: nothing changed"]
    lines += [str(a) for a in r.actions] or ["Nothing to do."]
    if r.waiting:
        lines.append(f"waiting: {r.waiting} new collections are over {cfg.max_new} (MAX_NEW) and follow next round")
    return lines


def plan(cfg: Config) -> int:
    if cfg.mode == "off":
        print("mode: off: nothing to do")
        return 0
    r = sync.prepare(_jf(cfg), state.load(cfg.state_file), cfg.mode, _limits(cfg))
    print("\n".join(_report(cfg, r)))
    return 0


def run_once(cfg: Config) -> int:
    if cfg.mode == "off":
        print("mode: off: nothing to do")
        return 0
    with state.locked(cfg.state_file):
        st = state.load(cfg.state_file)
        jf = _jf(cfg)
        r = sync.prepare(jf, st, cfg.mode, _limits(cfg))
        lines = _report(cfg, r)
        print("\n".join(lines), flush=True)
        if r.skipped:
            return 0
        if cfg.mode == "preview":
            state.save(cfg.state_file, st)  # only the title counts, for the shrink guard
            print("preview: nothing was changed. Set LOMBO_GENRES_MODE=on to apply.")
            return 0
        sync.apply(jf, r.actions, st, lambda: state.save(cfg.state_file, st))
        state.save(cfg.state_file, st)
    if r.actions and cfg.webhook_url:
        notify.send(cfg.webhook_url, "LomboGenres changed the genre collections:\n" + "\n".join(lines[1:]))
    return 0


def main(argv: list[str] | None = None, env: dict[str, str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="lombo-genres", description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    p.add_argument("--version", action="version", version=__version__)
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("doctor")
    sub.add_parser("plan")
    run = sub.add_parser("run")
    run.add_argument("--loop", action="store_true")
    args = p.parse_args(argv)

    try:
        cfg = from_env(dict(os.environ) if env is None else env)
    except ConfigError as e:
        print(f"[FAIL] settings: {e}", file=sys.stderr)
        return 2

    try:
        if args.cmd == "doctor":
            return doctor(cfg)
        if args.cmd == "plan":
            return plan(cfg)
        while True:
            try:
                run_once(cfg)
            except (JellyfinError, state.StateError, notify.NotifyError) as e:
                print(f"[FAIL] {e}", file=sys.stderr)  # a loop survives one bad round
                if not args.loop:
                    return 1
            if not args.loop:
                return 0
            time.sleep(cfg.interval_seconds)
    except JellyfinError as e:
        print(f"[FAIL] {e}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
