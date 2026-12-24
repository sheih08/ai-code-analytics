"""Use the team's real packages when available, with only HTTP simulated."""

import csv
import json
from collections import Counter
from io import StringIO
from pathlib import Path
from unittest.mock import Mock

import pytest
from fastapi.testclient import TestClient

from api.main import app
from reporting import service
from reporting.refresh import main, refresh_dataset

EXAMPLES = Path(__file__).resolve().parents[1] / "examples"


def example(name):
    return json.loads((EXAMPLES / f"{name}.json").read_text(encoding="utf-8"))


@pytest.mark.parametrize("online", [False, True], ids=["offline", "online"])
@pytest.mark.parametrize("change", [
    {"extra": "unexpected"}, {"author_id": 2**63}, {"author_id": False},
    {"source": ""}, {"type": "bot"}, {"valid_from": "2026-01-01"},
    {"valid_to": "2025-01-01T00:00:00Z"},
])
def test_bad_actor_before_network_or_db(online, change, tmp_path, monkeypatch, capsys):
    pytest.importorskip("database")
    labels = example("actors")
    labels["actors"][0].update(change)
    path = tmp_path / "labels.json"
    path.write_text(json.dumps(labels), encoding="utf-8")
    db = tmp_path / "new" / "shop.sqlite"
    args = ["--db", str(db), "--labels", str(path)]
    if online:
        pytest.importorskip("gitlab_integration.client")
        pytest.importorskip("analytics")
        get = Mock(side_effect=AssertionError("Unexpected GitLab request"))
        monkeypatch.setattr("requests.Session.get", get)
        monkeypatch.setenv("GITLAB_TOKEN", "test-token")
        args += ["--base-url", "https://gitlab.example.org", "--project-id", "7",
                 "--release-map", str(EXAMPLES / "releases.json")]
    else:
        args += ["--measured", str(EXAMPLES / "measured.json")]
    assert main(args) == 1
    if online:
        get.assert_not_called()
    assert not db.parent.exists()
    assert not capsys.readouterr().out


def _check_download(client, report):
    params = {"project_id": 7, "release_tag": "v1"}
    csv_result = client.get("/reports/export", params=params)
    assert csv_result.content == service.export_csv(report)
    rows = list(csv.DictReader(StringIO(csv_result.content.decode("utf-8-sig"), newline="")))
    assert len(rows) == 4
    counts = Counter()
    for row in rows:
        assert row["dataset_id"] == report["meta"]["dataset_id"]
        if row["complete"] == "True":
            counts[row["category"]] += int(row["additions"]) + int(row["deletions"])
    assert counts == {"ai": 150, "human": 200, "unknown": 50}
    for category, count in counts.items():
        assert count == report["summary"][category + "_changes"]
    assert client.get("/reports/export", params={**params, "format": "json"}).json() == report


def test_offline_import_and_repeat(tmp_path, capsys):
    database = pytest.importorskip("database")
    db = tmp_path / "new" / "shop.sqlite"
    args = ["--db", str(db), "--labels", str(EXAMPLES / "actors.json"),
            "--measured", str(EXAMPLES / "measured.json")]
    with pytest.raises(RuntimeError):
        database.get_catalog(str(db), "missing")
    assert not db.exists()
    assert main(args) == 0
    result = capsys.readouterr().out
    dataset_id = result.split()[0].removeprefix("dataset_id=")
    assert database.get_catalog(str(db), dataset_id)["dataset_id"] == dataset_id
    assert main(args) == 0
    assert capsys.readouterr().out == result


def _shop_session(raw):
    """Translate the raw fixture back to GitLab's project-scoped HTTP responses."""
    project = raw["projects"][0]
    group = raw["groups"][0]
    base = f"{raw['source']}/api/v4/projects/{project['project_id']}"
    mrs = base + "/merge_requests"
    pages = {
        base: {"id": project["project_id"], "name": project["name"],
               "namespace": {"id": group["group_id"], "kind": "group",
                             "name": group["name"], "parent_id": group["parent_id"]}},
        mrs: [],
        base + "/releases": [{"tag_name": r["tag"], "released_at": r["released_at"]}
                             for r in raw["releases"]],
    }
    for mr in raw["merge_requests"]:
        row = {k: mr[k] for k in ("project_id", "state", "target_branch", "created_at",
                                  "merged_at", "web_url")}
        row.update(iid=mr["mr_id"], author={"id": mr["author_id"]},
                   merge_user={"id": mr["merge_user_id"]} if mr["merged_at"] else None)
        pages[mrs].append(row)
        pages[f"{mrs}/{mr['mr_id']}/diffs"] = mr["files"]

    def get(url, **kwargs):
        assert kwargs["headers"]["PRIVATE-TOKEN"] == "fake-token"
        response = Mock(status_code=200, headers={})
        response.json.return_value = pages[url]
        return response

    session = Mock()
    session.get.side_effect = get
    return session


def test_refresh_then_read_without_network(tmp_path, monkeypatch):
    database = pytest.importorskip("database")
    analytics = pytest.importorskip("analytics")
    pytest.importorskip("gitlab_integration.client")
    raw = example("raw")
    db = str(tmp_path / "shop.sqlite")
    session = _shop_session(raw)
    dataset_id = refresh_dataset(db, raw["source"], 7, labels=example("actors"),
                                 release_map=example("releases"), token="fake-token",
                                 session=session)
    assert session.get.called
    session.get.reset_mock()
    session.get.side_effect = AssertionError("Unexpected second fetch")
    monkeypatch.delenv("GITLAB_TOKEN", raising=False)
    expected = example("report")
    for _ in range(2):
        selection = database.load_selection(db, dataset_id, example("filters"))
        report = analytics.build_report(selection)
        # A fresh GitLab snapshot has its own timestamp and storage ID.
        expected["meta"].update(dataset_id=dataset_id,
                                captured_at=selection["snapshot"]["captured_at"])
        assert report == expected
    monkeypatch.setenv("UC4_DB_PATH", db)
    monkeypatch.setenv("UC4_DATASET_ID", dataset_id)
    with TestClient(app) as client:
        assert client.get("/analytics/report?project_id=7&release_tag=v1").json() == expected
        _check_download(client, expected)
    session.get.assert_not_called()


@pytest.fixture
def imported(tmp_path, monkeypatch, capsys):
    pytest.importorskip("database")
    pytest.importorskip("analytics")
    db = str(tmp_path / "offline.sqlite")
    monkeypatch.setenv("UC4_DB_PATH", db)
    monkeypatch.delenv("GITLAB_TOKEN", raising=False)

    def store(measured=None, labels=None):
        source, actors = tmp_path / "measured.json", tmp_path / "actors.json"
        source.write_text(json.dumps(measured or example("measured")), encoding="utf-8")
        actors.write_text(json.dumps(labels or example("actors")), encoding="utf-8")
        assert main(["--db", db, "--labels", str(actors), "--measured", str(source)]) == 0
        return capsys.readouterr().out.split()[0].removeprefix("dataset_id=")

    dataset_id = store()
    monkeypatch.setenv("UC4_DATASET_ID", dataset_id)
    return db, dataset_id, store


def test_integration_report_and_period(imported):
    db, dataset_id, _ = imported
    expected = example("report")
    expected["meta"]["dataset_id"] = dataset_id
    assert service.get_report(db, dataset_id, example("filters")) == expected
    with TestClient(app) as client:
        assert client.get("/analytics/report?project_id=7&release_tag=v1").json() == expected
        _check_download(client, expected)
        period = client.get("/analytics/report", params={
            "start": "2026-12-02T00:00:00Z", "end": "2026-12-04T00:00:00Z",
        }).json()
        assert [m["mr_id"] for m in period["merge_requests"]] == [2, 3]
        assert period["summary"]["total_changes"] == 250
        assert period["summary"]["ai_percentage"] == 20
        empty = client.get("/analytics/report", params={
            "start": "2026-11-01T00:00:00Z", "end": "2026-11-02T00:00:00Z",
        })
        assert empty.status_code == 200 and empty.json()["meta"]["status"] == "empty"
        assert empty.json()["summary"]["ai_percentage"] is None
        for query in ("project_id=8", "group_id=99", "dataset_id=absent", "project_id=7&release_tag=v3"):
            assert client.get("/analytics/report?" + query).status_code == 404


@pytest.mark.parametrize("reason", ["incomplete_diff", "unknown_membership"])
def test_integration_partial(imported, reason):
    _, _, store = imported
    data = example("measured")
    if reason == "incomplete_diff":
        mr = next(m for m in data["merge_requests"] if m["mr_id"] == 3)
        mr["files_complete"] = False
        mr["files"][0].update(complete=False, additions=None, deletions=None)
    else:
        data["releases"][0].update(mr_ids=[], membership_known=False)
    version = store(measured=data)
    with TestClient(app) as client:
        result = client.get("/analytics/report", params={
            "project_id": 7, "release_tag": "v1", "dataset_id": version,
        })
    assert result.status_code == 200
    report = result.json()
    assert report["meta"]["status"] == "partial"
    assert reason in {w["code"] for w in report["warnings"]}
    if reason == "incomplete_diff":
        assert report["summary"]["total_changes"] == 350
        assert report["summary"]["incomplete_files"] == 1
    else:
        assert report["merge_requests"] == []
        assert report["summary"]["ai_percentage"] is None


def test_integration_old_version_after_relabel(imported):
    db, original, store = imported
    labels = example("actors")
    labels["labels_version"] = "demo-v2"
    labels["actors"] = [actor for actor in labels["actors"] if actor["author_id"] != 103]
    changed = store(labels=labels)
    assert original != changed
    assert service.get_report(db, changed, example("filters"))["summary"]["ai_percentage"] == 25
    assert service.get_report(db, original, example("filters"))["summary"]["ai_percentage"] == 37.5
