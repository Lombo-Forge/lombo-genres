"""Settings, the client, the state file and the commands."""

import os

import pytest

from lombo_genres import notify, state
from lombo_genres.cli import main
from lombo_genres.config import ConfigError, _mode, from_env
from lombo_genres.jellyfin import Jellyfin, JellyfinError


def test_config_defaults_are_safe(env):
    cfg = from_env({k: v for k, v in env.items() if k != "LOMBO_GENRES_MODE"})
    assert cfg.mode == "preview"
    assert (cfg.min_items, cfg.max_genres, cfg.max_new, cfg.interval_seconds) == (3, 40, 25, 43200)
    assert (
        from_env({"LOMBO_GENRES_JELLYFIN_URL": "http://j:8096", "LOMBO_GENRES_JELLYFIN_API_KEY": "k"}).state_file
        == "/data/state.json"
    )


@pytest.mark.parametrize(
    ("raw", "want"),
    [
        ("", "preview"),
        ("true", "on"),
        ("ON", "on"),
        ("false", "off"),
        ("0", "off"),
        ("preview", "preview"),
        ("remove", "remove"),
    ],
)
def test_mode_words(raw, want):
    assert _mode(raw) == want


def test_a_mode_typo_is_an_error_not_a_guess():
    with pytest.raises(ConfigError, match="LOMBO_GENRES_MODE must be one of"):
        _mode("nonsense")


@pytest.mark.parametrize(
    ("name", "value"),
    [
        ("LOMBO_GENRES_JELLYFIN_URL", "jellyfin:8096"),
        ("LOMBO_GENRES_JELLYFIN_API_KEY", "changeme"),
        ("LOMBO_GENRES_WEBHOOK_URL", "ftp://x"),
        ("LOMBO_GENRES_INTERVAL_SECONDS", "5"),
        ("LOMBO_GENRES_INTERVAL_SECONDS", "soon"),
        ("LOMBO_GENRES_MIN_ITEMS", "0"),
        ("LOMBO_GENRES_MAX", "x"),
        ("LOMBO_GENRES_MAX_NEW", "0"),
        ("LOMBO_GENRES_MODE", "maybe"),
    ],
)
def test_config_rejects_bad_values_and_names_the_setting(env, name, value):
    with pytest.raises(ConfigError, match=name):
        from_env({**env, name: value})


def test_env_example_lists_every_setting():
    here = os.path.dirname(__file__)
    with open(os.path.join(here, "..", ".env.example")) as f:
        names = {line.split("=")[0] for line in f if line.startswith("LOMBO_GENRES_")}
    with open(os.path.join(here, "..", "src", "lombo_genres", "config.py")) as f:
        src = f.read()
    used = {n for n in names if f'"{n.removeprefix("LOMBO_GENRES_")}"' in src}
    assert used == names
    assert len(names) == 9


def test_client_sends_the_key_and_reports_failures(fake):
    Jellyfin(fake.url, "good-key").info()
    with pytest.raises(JellyfinError, match="HTTP 401") as e:
        Jellyfin(fake.url, "wrong").info()
    assert e.value.status == 401
    with pytest.raises(JellyfinError):
        Jellyfin("http://127.0.0.1:1", "k", timeout=1).public_info()


def test_client_without_users_or_without_an_id(fake):
    fake.users = []
    with pytest.raises(JellyfinError, match="no Jellyfin user"):
        Jellyfin(fake.url, "good-key").viewer()
    fake.users = [{"Id": "u1", "Policy": {}}]
    assert Jellyfin(fake.url, "good-key").viewer()["Id"] == "u1"


def test_delete_of_a_missing_collection_is_fine_other_errors_are_not(fake):
    jf = Jellyfin(fake.url, "good-key")
    jf.delete("nope")  # 404: already gone
    assert jf.unlink("nope", "admin1") is False  # 400: already gone
    with pytest.raises(JellyfinError):
        Jellyfin(fake.url, "wrong").delete("nope")
    with pytest.raises(JellyfinError):
        Jellyfin(fake.url, "wrong").members("nope", "admin1")


def test_create_without_an_id_is_an_error(fake, monkeypatch):
    jf = Jellyfin(fake.url, "good-key")
    monkeypatch.setattr(jf, "_call", lambda *a, **k: {})
    with pytest.raises(JellyfinError, match="no id"):
        jf.create("Action", ["m1"])


def test_notify_posts_json(fake):
    notify.send(fake.url + "/hook", "hello")
    assert fake.hooks()
    with pytest.raises(notify.NotifyError):
        notify.send("http://127.0.0.1:1/hook", "x", timeout=1)


def test_state_file_round_trip_and_damage(tmp_path):
    p = str(tmp_path / "sub" / "state.json")
    assert state.load(p) == state.empty()
    state.save(p, {"collections": {"Action": "c1"}, "last_total": {"Movie": 3}})
    assert state.load(p)["collections"] == {"Action": "c1"}
    (tmp_path / "sub" / "state.json").write_text("[1]")
    assert state.load(p) == state.empty()
    (tmp_path / "sub" / "state.json").write_text('{"collections": 3}')
    assert state.load(p) == state.empty()


def test_state_save_and_lock_fail_with_a_message(tmp_path):
    (tmp_path / "file").write_text("")
    with pytest.raises(state.StateError, match="cannot write"):
        state.save(str(tmp_path / "file" / "state.json"), state.empty())
    with pytest.raises(state.StateError, match="cannot take the lock"), state.locked(str(tmp_path / "file" / "s.json")):
        pass


def test_a_second_run_waits_for_the_lock_then_gives_up(tmp_path):
    p = str(tmp_path / "state.json")
    with state.locked(p), pytest.raises(state.StateError, match="another run"), state.locked(p, wait=0.1):
        pass


def test_doctor_passes_and_fails(env, fake, capsys, tmp_path):
    fake.titles["Movie"] = [{"Id": "m1", "Genres": ["Action"]}]
    assert main(["doctor"], env) == 0
    out = capsys.readouterr().out
    assert "[FAIL]" not in out
    assert "titles readable: 1 movies, 0 shows" in out
    assert "user to read collections as: admin" in out
    assert main(["doctor"], {**env, "LOMBO_GENRES_JELLYFIN_API_KEY": "wrong"}) == 1
    assert "API key accepted: GET /System/Info: HTTP 401" in capsys.readouterr().out
    (tmp_path / "file").write_text("")
    assert main(["doctor"], {**env, "LOMBO_GENRES_STATE_FILE": str(tmp_path / "file" / "s.json")}) == 1
    assert "state file writable" in capsys.readouterr().out


def test_bad_settings_exit_2(capsys):
    assert main(["plan"], {}) == 2
    assert "LOMBO_GENRES_JELLYFIN_URL" in capsys.readouterr().err


def test_plan_fails_cleanly_when_jellyfin_is_down(env, capsys):
    assert main(["plan"], {**env, "LOMBO_GENRES_JELLYFIN_URL": "http://127.0.0.1:1"}) == 1
    assert "[FAIL]" in capsys.readouterr().err


def test_loop_survives_a_bad_round(env, monkeypatch, capsys):
    rounds = []

    def sleep(_s):
        rounds.append(1)
        if len(rounds) == 2:
            raise KeyboardInterrupt

    monkeypatch.setattr("lombo_genres.cli.time.sleep", sleep)
    with pytest.raises(KeyboardInterrupt):
        main(["run", "--loop"], {**env, "LOMBO_GENRES_JELLYFIN_URL": "http://127.0.0.1:1"})
    assert capsys.readouterr().err.count("[FAIL]") == 2
