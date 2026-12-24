import json
import sqlite3
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from pathlib import Path
from threading import Barrier

import pytest
from database import (
    get_catalog,
    init_db,
    load_selection,
    normalize_snapshot,
    save_dataset,
)


def example(name):
    path = Path(__file__).resolve().parents[1] / "examples" / f"{name}.json"
    return json.loads(path.read_text(encoding="utf-8"))


ALL = dict.fromkeys(example("filters"))
PERIOD = dict(ALL, start="2026-12-02T00:00:00Z", end="2026-12-04T00:00:00Z")


@pytest.fixture
def db(tmp_path):
    path = str(tmp_path / "data" / "test.sqlite")
    init_db(path)
    return path


def select(db, data, filters=ALL, labels=None):
    version = save_dataset(
        db, data, labels if labels is not None else example("actors")
    )
    return load_selection(db, version, filters)


def test_reference(db):
    data = example("measured")
    labels = example("actors")
    filters = example("filters")
    snapshot = normalize_snapshot(data)
    assert snapshot == normalize_snapshot(snapshot) == example("snapshot")
    version = save_dataset(db, snapshot, labels)
    init_db(db)
    assert get_catalog(db, version) == dict(example("catalog"), dataset_id=version)
    output = load_selection(db, version, filters)
    assert output == dict(example("selection"), dataset_id=version)
    assert json.loads(json.dumps(output)) == output
    assert (
        data == example("measured")
        and labels == example("actors")
        and filters == example("filters")
    )
    assert snapshot == example("snapshot")
    assert (
        sum(
            f["additions"] + f["deletions"]
            for m in output["snapshot"]["merge_requests"]
            for f in m["files"]
        )
        == 400
    )


def test_repeat(db):
    data = example("measured")
    labels = example("actors")
    first = save_dataset(db, data, labels)
    labels["actors"].reverse()
    data["captured_at"] = "2027-01-01T00:00:00Z"
    data["merge_requests"].reverse()
    data["merge_requests"] *= 2
    data["releases"][0]["mr_ids"] = [4, 3, 2, 1, 1]
    assert save_dataset(db, data, labels) == first
    assert get_catalog(db, first)["captured_at"] == example("snapshot")["captured_at"]
    with closing(sqlite3.connect(db)) as conn:
        assert conn.execute("SELECT count(*) FROM merge_requests").fetchone() == (6,)
        assert conn.execute("PRAGMA foreign_key_check").fetchall() == []


def test_concurrent(db):
    barrier = Barrier(2)

    def load(_):
        barrier.wait()
        return save_dataset(db, example("snapshot"), example("actors"))

    with ThreadPoolExecutor(2) as pool:
        assert len(set(pool.map(load, range(2)))) == 1
    with closing(sqlite3.connect(db)) as conn:
        assert conn.execute("SELECT count(*) FROM file_changes").fetchone() == (6,)


def test_rollback(db):
    old = select(db, example("snapshot"))
    with closing(sqlite3.connect(db)) as conn:
        conn.execute(
            """CREATE TRIGGER fail BEFORE INSERT ON file_changes WHEN NEW.mr_id=3
            BEGIN SELECT RAISE(ABORT,'test failure'); END"""
        )
        with pytest.raises(ValueError):
            select(db, dict(example("snapshot"), source="https://other.example.org"))
        assert conn.execute("SELECT count(*) FROM datasets").fetchone() == (1,)
        assert conn.execute("SELECT count(*) FROM file_changes").fetchone() == (6,)
    assert load_selection(db, old["dataset_id"], ALL) == old


def test_period(db):
    snapshot = select(db, example("snapshot"), PERIOD)["snapshot"]
    assert [m["mr_id"] for m in snapshot["merge_requests"]] == [2, 3]
    assert snapshot["releases"][0]["mr_ids"] == [2, 3]
    assert (
        sum(
            f["additions"] + f["deletions"]
            for m in snapshot["merge_requests"]
            for f in m["files"]
        )
        == 250
    )


def test_boundaries(db):
    data = example("snapshot")
    for m, t in zip(
        data["merge_requests"],
        [
            "2026-12-02T03:00:00+03:00",
            "2026-12-03T23:59:59.999999Z",
            PERIOD["end"],
            None,
        ],
    ):
        m["merged_at"] = t
    data["merge_requests"][4].update(state="merged", target_branch="dev")
    snapshot = select(db, data, PERIOD)["snapshot"]
    assert [m["mr_id"] for m in snapshot["merge_requests"]] == [1, 2]
    assert snapshot["warnings"][0]["code"] == "missing_merged_at"
    assert len(select(db, data)["snapshot"]["merge_requests"]) == 4


def test_many_to_many(db):
    data = example("snapshot")
    data["releases"].append(dict(data["releases"][0], tag="v2", mr_ids=[2]))
    files = data["merge_requests"][1]["files"]
    files.extend([files[0], dict(files[0], path="b.py")])
    labels = example("actors")
    labels["actors"].append(dict(labels["actors"][1], type="ai"))
    for tag in [None, "v1", "v2"]:
        f = PERIOD if tag is None else dict(example("filters"), release_tag=tag)
        out = select(db, data, f, labels)
        snap = out["snapshot"]
        assert (
            len(next(m for m in snap["merge_requests"] if m["mr_id"] == 2)["files"])
            == 2
        )
        assert len(snap["releases"]) == (1 if tag else 2)
        assert [w["code"] for w in snap["warnings"]] == ["ambiguous_label"]
        assert sum(a["author_id"] == 102 for a in out["labels"]["actors"]) == 2


def test_versions(db):
    data = example("snapshot")
    old = select(db, data)
    labels = example("actors")
    labels["actors"][2]["type"] = "human"
    new = select(db, data, labels=labels)
    assert old["dataset_id"] != new["dataset_id"]
    assert new["labels"] == labels
    assert load_selection(db, old["dataset_id"], ALL) == old


def test_scope(db):
    data = example("snapshot")
    data["groups"].append(dict(group_id=1, name="child", parent_id=2))
    data["projects"][0]["group_id"] = 1
    data["projects"].append(dict(project_id=8, name="personal", group_id=None))
    data["merge_requests"].append(dict(data["merge_requests"][0], project_id=8))
    assert len(select(db, data)["snapshot"]["merge_requests"]) == 5
    for group in [1, 2]:
        snap = select(db, data, dict(ALL, group_id=group))["snapshot"]
        assert len(snap["merge_requests"]) == 4
        assert len(snap["groups"]) == group
    data["groups"][0]["parent_id"] = 1
    with pytest.raises(ValueError, match="Цикл"):
        select(db, data)


@pytest.mark.parametrize(
    "known,ids,expected",
    [
        (True, [], []),
        (False, [], ["unknown_membership"]),
        (True, [1, 999], ["missing_release_mr", "unknown_membership"]),
    ],
)
def test_membership(db, known, ids, expected):
    data = example("snapshot")
    data["releases"][0].update(membership_known=known, mr_ids=ids)
    out = select(db, data, example("filters"))
    assert out["snapshot"]["merge_requests"] == out["labels"]["actors"] == []
    assert sorted(w["code"] for w in out["snapshot"]["warnings"]) == expected


def test_partial(db):
    data = example("snapshot")
    data["groups"][0]["parent_id"] = 99
    data["merge_requests"][0].update(author_id=None, files=[], files_complete=False)
    data["merge_requests"][1]["files"][0].update(
        complete=False, additions=None, deletions=None
    )
    snap = select(db, data)["snapshot"]
    assert snap["merge_requests"][0]["author_id"] is None
    assert snap["merge_requests"][0]["files"] == []
    assert not snap["merge_requests"][1]["files_complete"]
    assert {w["code"] for w in snap["warnings"]} == {
        "missing_parent",
        "incomplete_diff",
    }


def test_empty_and_missing(db, tmp_path):
    data = dict(example("snapshot"), merge_requests=[], releases=[])
    out = select(db, data, example("filters") | {"release_tag": None})
    assert out["snapshot"]["merge_requests"] == []
    assert get_catalog(db, out["dataset_id"])["projects"] == data["projects"]
    assert select(db, dict(data, projects=[], groups=[]))["snapshot"]["projects"] == []
    for f in [example("filters"), dict(ALL, project_id=99), dict(ALL, group_id=99)]:
        with pytest.raises(LookupError):
            load_selection(db, out["dataset_id"], f)
    with pytest.raises(LookupError):
        get_catalog(db, "missing")
    path = tmp_path / "absent.db"
    with pytest.raises(RuntimeError):
        get_catalog(str(path), "missing")
    assert not path.exists()


@pytest.mark.parametrize(
    "changes",
    [
        {"project_id": True},
        {"project_id": 7, "group_id": 2},
        {"release_tag": "v1"},
        {"start": PERIOD["start"]},
        {"start": PERIOD["end"], "end": PERIOD["end"]},
        {"start": "2026-01-01", "end": PERIOD["end"]},
        dict(PERIOD, project_id=7, release_tag="v1"),
    ],
)
def test_bad_filters(db, changes):
    with pytest.raises(ValueError):
        load_selection(db, "unused", ALL | changes)


@pytest.mark.parametrize(
    "updates",
    [
        {"author_id": False},
        {"files_complete": 1},
        {"project_id": 99},
        {"created_at": "invalid"},
        {"mr_id": 0},
    ],
)
def test_invalid_mr(updates):
    data = example("snapshot")
    data["merge_requests"][0].update(updates)
    with pytest.raises(ValueError):
        normalize_snapshot(data)


def test_invalid_inputs(db):
    data = example("snapshot")
    files = data["merge_requests"][0]["files"]
    for changes in [
        dict(additions=True),
        dict(deletions=-1),
        dict(diff="raw"),
        dict(additions=1),
    ]:
        files.append(dict(files[0], **changes))
        with pytest.raises(ValueError):
            normalize_snapshot(data)
        files.pop()
    with pytest.raises(ValueError):
        normalize_snapshot(example("raw"))
    labels = example("actors")
    labels["actors"][0]["valid_to"] = labels["actors"][0]["valid_from"]
    with pytest.raises(ValueError):
        save_dataset(db, data, labels)
