"""The genre-collection rules, end to end against the fake Jellyfin (tests/conftest.py)."""

import json

import pytest

from conftest import movies
from lombo_genres import core, state
from lombo_genres.cli import main


def recorded(env):
    return state.load(env["LOMBO_GENRES_STATE_FILE"])["collections"]


def run(env, **over):
    return main(["run"], {**env, **{f"LOMBO_GENRES_{k.upper()}": str(v) for k, v in over.items()}})


def test_pure_helpers():
    g = core.by_genre([{"Id": "a", "Genres": ["Action", "Drama"]}, {"Id": "b", "Genres": ["Action"]}, {"Id": "c"}])
    assert g == {"Action": {"a", "b"}, "Drama": {"a"}}
    assert core.wanted(g, 2) == {"Action": {"a", "b"}}
    assert [len(c) for c in core.chunks({str(i) for i in range(95)}, 40)] == [40, 40, 15]
    assert core.by_genre([{"Id": "x", "Genres": ["A" * 61, " Drama "]}]) == {"Drama": {"x"}}


def test_tv_genre_names_fold_into_the_movie_ones():
    g = core.by_genre(
        [
            {"Id": "m", "Genres": ["Action", "Science Fiction"]},
            {"Id": "s1", "Genres": ["Action & Adventure"]},
            {"Id": "s2", "Genres": ["Sci-Fi & Fantasy", "Reality"]},
        ]
    )
    assert g["Action"] == {"m", "s1"}
    assert g["Adventure"] == {"s1"}
    assert g["Science Fiction"] == {"m", "s2"}
    assert g["Fantasy"] == {"s2"}
    assert g["Reality"] == {"s2"}
    assert "Action & Adventure" not in g


def test_check_counts():
    assert core.check_counts({"Movie": 0, "Series": 0}, {}) == "Jellyfin returned no titles"
    assert core.check_counts({"Movie": 4, "Series": 0}, {"Movie": 10}).startswith(
        "Jellyfin returned 4 Movie titles, down from 10 ("
    )
    assert core.check_counts({"Movie": 5, "Series": 0}, {"Movie": 10}) is None


def test_one_collection_per_genre_holds_movies_and_shows_together(env, fake):
    fake.titles["Movie"] = movies({"Action": 2, "Western": 2})
    fake.titles["Series"] = [{"Id": f"s{i}", "Genres": ["Action & Adventure"]} for i in range(2)] + [
        {"Id": f"r{i}", "Genres": ["Reality"]} for i in range(3)
    ]
    assert run(env) == 0
    assert sorted(fake.by_name()) == ["Action", "Reality"]  # Western (2) and Adventure (2) are too small
    assert fake.by_name()["Action"] == {"m1", "m2", "s0", "s1"}  # two movies and two shows in one collection
    assert set(recorded(env)) == {"Action", "Reality"}


def test_second_run_changes_nothing_then_follows_the_library(env, fake, capsys):
    fake.titles["Movie"] = movies({"Action": 4})
    run(env)
    writes = len(fake.writes)
    run(env)
    assert len(fake.writes) == writes  # nothing to do
    assert "Nothing to do." in capsys.readouterr().out
    fake.titles["Movie"] = [*fake.titles["Movie"][1:], {"Id": "new", "Genres": ["Action"]}]  # one out, one in
    run(env)
    ids = fake.colls[recorded(env)["Action"]]["ids"]
    assert "new" in ids
    assert "m1" not in ids
    assert len(fake.colls) == 1


def test_a_genre_that_falls_below_the_minimum_loses_its_collection_only(env, fake):
    fake.titles["Movie"] = movies({"Action": 4, "Drama": 3})
    run(env)
    fake.titles["Movie"] = movies({"Action": 4, "Drama": 1})
    run(env)
    assert list(fake.by_name()) == ["Action"]
    assert list(recorded(env)) == ["Action"]
    assert not [w for w in fake.writes if w[0] == "DELETE" and w[1].startswith("/Items/m")]


def test_a_collection_deleted_by_hand_is_made_again(env, fake):
    fake.titles["Movie"] = movies({"Action": 4})
    run(env)
    fake.colls.clear()
    run(env)
    assert list(fake.by_name()) == ["Action"]


def test_empty_answer_from_jellyfin_deletes_nothing(env, fake, capsys):
    fake.titles["Movie"] = movies({"Action": 4})
    run(env)
    fake.titles["Movie"] = []
    before = json.dumps(fake.colls, default=sorted)
    assert run(env) == 0
    assert json.dumps(fake.colls, default=sorted) == before
    assert len(recorded(env)) == 1
    assert "skipped: Jellyfin returned no titles" in capsys.readouterr().out


def test_other_collections_are_never_touched(env, fake):
    fake.titles["Movie"] = movies({"Action": 4})
    fake.colls["other"] = {"name": "Leaving soon", "ids": {"m1"}}
    run(env)
    fake.titles["Movie"] = []
    run(env)
    fake.titles["Movie"] = movies({"Drama": 3})
    run(env)
    assert fake.colls["other"] == {"name": "Leaving soon", "ids": {"m1"}}
    assert not [w for w in fake.writes if "other" in w[1]]


def test_big_genres_are_created_in_chunks(env, fake):
    fake.titles["Movie"] = movies({"Action": 130})
    run(env)
    assert len(fake.colls[recorded(env)["Action"]]["ids"]) == 130
    assert all(len(p["ids"].split(",")) <= core.CHUNK for _, _, p in fake.writes if "ids" in p)


def test_titles_are_read_in_pages(env, fake, monkeypatch):
    monkeypatch.setattr("lombo_genres.jellyfin.PAGE", 7)
    fake.titles["Movie"] = movies({"Action": 30})
    run(env)
    assert len(fake.colls[recorded(env)["Action"]]["ids"]) == 30
    run(env)
    assert len(fake.colls) == 1


def test_collections_are_read_as_an_administrator(env, fake):
    fake.titles["Movie"] = movies({"Action": 4})
    run(env)
    run(env)
    assert fake.member_reads
    assert set(fake.member_reads) == {"admin1"}


def test_switched_off_does_nothing(env, fake, capsys):
    fake.titles["Movie"] = movies({"Action": 4})
    assert run(env, mode="off") == 0
    assert main(["plan"], {**env, "LOMBO_GENRES_MODE": "off"}) == 0
    assert fake.requests == []
    assert "mode: off" in capsys.readouterr().out


def test_preview_changes_nothing_but_remembers_the_counts(env, fake, capsys):
    fake.titles["Movie"] = movies({"Action": 4})
    assert run(env, mode="preview") == 0
    assert fake.writes == []
    assert fake.colls == {}
    st = state.load(env["LOMBO_GENRES_STATE_FILE"])
    assert st == {"collections": {}, "last_total": {"Movie": 4, "Series": 0}}
    out = capsys.readouterr().out
    assert "create Action (4 titles)" in out
    assert "preview: nothing was changed" in out


def test_plan_never_writes(env, fake, capsys, tmp_path):
    fake.titles["Movie"] = movies({"Action": 4})
    assert main(["plan"], env) == 0
    assert fake.writes == []
    assert not (tmp_path / "state.json").exists()
    assert "create Action (4 titles)" in capsys.readouterr().out


def test_remove_deletes_only_what_it_made(env, fake, capsys):
    fake.titles["Movie"] = movies({"Action": 4, "Drama": 3})
    fake.colls["mine"] = {"name": "Leaving soon", "ids": {"m1"}}
    run(env)
    assert len(fake.colls) == 3
    assert main(["plan"], {**env, "LOMBO_GENRES_MODE": "remove"}) == 0
    assert len(fake.colls) == 3
    run(env, mode="remove")
    assert list(fake.colls) == ["mine"]
    assert recorded(env) == {}
    assert "delete Drama (mode remove)" in capsys.readouterr().out


def test_an_unrecorded_collection_with_the_exact_name_is_adopted_not_duplicated(env, fake, capsys):
    fake.titles["Movie"] = movies({"Action": 4})
    run(env)
    st = state.load(env["LOMBO_GENRES_STATE_FILE"])
    st["collections"] = {}  # the state file was lost
    state.save(env["LOMBO_GENRES_STATE_FILE"], st)
    run(env)
    assert len(fake.colls) == 1
    assert len(recorded(env)) == 1
    assert "adopt Action" in capsys.readouterr().out
    fake.colls["hand"] = {"name": "Drama Movies", "ids": set()}  # not ours, a different name from anything wanted
    fake.titles["Movie"] = movies({"Action": 4, "Western": 3})
    run(env)
    assert fake.colls["hand"]["name"] == "Drama Movies"


def test_an_adopted_collection_is_brought_in_line(env, fake):
    fake.titles["Movie"] = movies({"Action": 4})
    fake.colls["old"] = {"name": "Action", "ids": {"m1", "stray"}}
    run(env)
    assert recorded(env) == {"Action": "old"}
    assert fake.colls["old"]["ids"] == {"m1", "m2", "m3", "m4"}


def test_preview_does_not_record_an_adoption(env, fake):
    fake.titles["Movie"] = movies({"Action": 4})
    fake.colls["old"] = {"name": "Action", "ids": set()}
    run(env, mode="preview")
    assert recorded(env) == {}
    assert fake.colls["old"]["ids"] == set()


def test_a_damaged_state_file_starts_fresh_and_adopts(env, fake):
    fake.titles["Movie"] = movies({"Action": 4})
    run(env)
    with open(env["LOMBO_GENRES_STATE_FILE"], "w") as f:
        f.write("{not json")
    run(env)
    assert len(fake.colls) == 1
    assert len(recorded(env)) == 1


def test_a_run_that_died_after_creating_is_picked_up_next_time(env, fake):
    fake.titles["Movie"] = movies({"Action": 4})
    fake.die_after_create = True
    assert run(env) == 1
    fake.die_after_create = False
    run(env)
    assert list(fake.by_name()) == ["Action"]
    assert len(fake.colls) == 1


def test_a_collection_is_recorded_before_more_titles_are_added(env, fake, monkeypatch):
    fake.titles["Movie"] = movies({"Action": 50})
    seen = []
    orig = state.save
    monkeypatch.setattr(state, "save", lambda p, s: (seen.append(dict(s["collections"])), orig(p, s)))
    adds = []
    from lombo_genres import jellyfin

    real_add = jellyfin.Jellyfin.add

    def add(self, cid, ids):
        adds.append(dict(seen[-1]) if seen else {})
        return real_add(self, cid, ids)

    monkeypatch.setattr(jellyfin.Jellyfin, "add", add)
    run(env)
    assert adds
    assert adds[0] == {"Action": "c1"}


def test_caps_on_genres_and_new_collections(env, fake, capsys):
    spec = {f"G{i:02d}": 3 + i for i in range(10)}
    fake.titles["Movie"] = movies(spec)
    run(env, max=6, max_new=4)
    assert len(fake.colls) == 4  # 4 new this round
    assert "waiting: 2 new collections" in capsys.readouterr().out
    run(env, max=6, max_new=4)
    assert len(fake.colls) == 6  # the 6 biggest, never more
    assert sorted(core.wanted(core.by_genre(movies(spec)), 3, 6)) == [f"G{i:02d}" for i in range(4, 10)]


def test_a_sudden_drop_in_titles_touches_nothing(env, fake, capsys):
    fake.titles["Movie"] = movies({"Action": 10, "Drama": 10})
    run(env)
    before = {k: set(v["ids"]) for k, v in fake.colls.items()}
    fake.titles["Movie"] = movies({"Action": 3})  # 17 of 20 titles gone: mid-scan or unmounted
    run(env)
    assert {k: set(v["ids"]) for k, v in fake.colls.items()} == before
    assert len(recorded(env)) == 2
    assert "down from 20" in capsys.readouterr().out


def test_the_shrink_guard_survives_a_restart(env, fake):
    fake.titles["Movie"] = movies({"Action": 10, "Drama": 10})
    run(env)
    assert state.load(env["LOMBO_GENRES_STATE_FILE"])["last_total"] == {"Movie": 20, "Series": 0}
    fake.titles["Movie"] = movies({"Action": 3})
    run(env)  # a new process: the guard is read from the state file
    assert len(fake.colls) == 2


def test_a_real_shrink_is_accepted_once_last_total_is_removed(env, fake):
    fake.titles["Movie"] = movies({"Action": 10, "Drama": 10})
    run(env)
    fake.titles["Movie"] = movies({"Action": 3})
    run(env)
    assert len(fake.colls) == 2
    st = state.load(env["LOMBO_GENRES_STATE_FILE"])
    del st["last_total"]
    state.save(env["LOMBO_GENRES_STATE_FILE"], st)
    run(env)
    assert list(fake.by_name()) == ["Action"]
    assert list(recorded(env)) == ["Action"]


def test_if_either_library_cannot_be_read_nothing_changes(env, fake, capsys):
    fake.titles["Movie"] = movies({"Action": 4})
    fake.titles["Series"] = [{"Id": f"s{i}", "Genres": ["Action"]} for i in range(3)]
    run(env)
    before = {k: set(v["ids"]) for k, v in fake.colls.items()}
    writes = len(fake.writes)
    fake.fail_on = "Series"  # half a library must not look like "all shows removed"
    assert run(env) == 1
    assert {k: set(v["ids"]) for k, v in fake.colls.items()} == before
    assert len(fake.writes) == writes
    assert "HTTP 500" in capsys.readouterr().err


def test_a_deleted_collection_that_is_no_longer_wanted_is_forgotten(env, fake):
    fake.titles["Movie"] = movies({"Action": 4, "Drama": 3})
    run(env)
    del fake.colls[recorded(env)["Drama"]]  # deleted by hand; Jellyfin now answers 404/400 for it
    fake.titles["Movie"] = movies({"Action": 4, "Drama": 1})
    assert run(env) == 0
    assert list(recorded(env)) == ["Action"]


@pytest.mark.parametrize("mode", ["on", "preview"])
def test_webhook_only_when_something_changed_live(env, fake, mode):
    fake.titles["Movie"] = movies({"Action": 4})
    hook = {**env, "LOMBO_GENRES_WEBHOOK_URL": fake.url + "/hook", "LOMBO_GENRES_MODE": mode}
    main(["run"], hook)
    main(["run"], hook)
    sent = fake.hooks()
    if mode == "preview":
        assert sent == []
    else:
        assert len(sent) == 1
        assert "create Action (4 titles)" in json.loads(sent[0]["body"])["content"]


def unlinks(fake):
    return [w for w in fake.writes if w[0] == "POST" and w[1].startswith("/Items/")]


def test_a_new_collection_is_unlinked_from_tmdb_and_locked(env, fake):
    fake.titles["Movie"] = movies({"Action": 4})
    run(env)
    cid = recorded(env)["Action"]
    assert fake.colls[cid]["prov"] == {}
    assert fake.colls[cid]["lock"] is True
    assert len(unlinks(fake)) == 1
    run(env)  # clean and locked now: no second call
    assert len(unlinks(fake)) == 1


def test_a_recorded_collection_with_a_tmdb_id_is_unlinked(env, fake):
    fake.titles["Movie"] = movies({"Action": 4})
    run(env)
    cid = recorded(env)["Action"]
    fake.colls[cid]["prov"] = {"Tmdb": "1758100"}  # Jellyfin's refresh matched the name to a TMDb collection
    run(env)
    assert fake.colls[cid]["prov"] == {}
    assert fake.colls[cid]["lock"] is True
    assert fake.colls[cid]["ids"] == {"m1", "m2", "m3", "m4"}  # the posted item changed nothing else


def test_an_unrecorded_collection_with_a_tmdb_id_is_not_touched(env, fake):
    fake.titles["Movie"] = movies({"Action": 4, "Drama": 4})
    run(env)
    fake.colls["other"] = {"name": "Franchise", "ids": {"m1"}, "prov": {"Tmdb": "5"}, "lock": False}
    run(env)
    assert fake.colls["other"]["prov"] == {"Tmdb": "5"}
    assert fake.colls["other"]["lock"] is False
    assert not [w for w in fake.writes if "other" in w[1]]


def test_preview_does_not_unlink(env, fake):
    fake.titles["Movie"] = movies({"Action": 4})
    run(env)
    cid = recorded(env)["Action"]
    fake.colls[cid]["prov"] = {"Tmdb": "1"}
    fake.writes.clear()
    run(env, mode="preview")
    assert fake.writes == []
    assert fake.colls[cid]["prov"] == {"Tmdb": "1"}
