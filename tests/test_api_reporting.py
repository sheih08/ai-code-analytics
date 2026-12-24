"""Exercise the API and service together with only storage and analytics replaced."""

import json
import sys
from pathlib import Path
from unittest.mock import Mock

import pytest
from fastapi.testclient import TestClient

from api.main import app
from reporting import service

EXAMPLES = Path(__file__).resolve().parents[1] / "examples"
V1 = {"project_id": 7, "release_tag": "v1"}


def example(name):
    return json.loads((EXAMPLES / f"{name}.json").read_text(encoding="utf-8"))


@pytest.fixture
def modules(monkeypatch, tmp_path):
    db = tmp_path / "test.sqlite"
    db.touch()
    monkeypatch.setenv("UC4_DB_PATH", str(db))
    monkeypatch.setenv("UC4_DATASET_ID", "sample-01")
    storage, analytics = Mock(), Mock()
    monkeypatch.setitem(sys.modules, "database", storage)
    monkeypatch.setitem(sys.modules, "analytics", analytics)
    storage.get_catalog.return_value = example("catalog")
    storage.load_selection.return_value = example("selection")
    analytics.build_report.return_value = example("report")
    return str(db), storage, analytics


@pytest.fixture
def client(modules):
    with TestClient(app) as http:
        yield http


def test_service(modules):
    db, storage, analytics = modules
    assert service.get_catalog(db, "sample-01") == example("catalog")
    storage.get_catalog.assert_called_once_with(db, "sample-01")
    inputs = dict(V1)
    report = service.get_report(db, "sample-01", inputs)
    assert inputs == V1
    storage.load_selection.assert_called_once_with(db, "sample-01", example("filters"))
    analytics.build_report.assert_called_once_with(storage.load_selection.return_value)
    assert report is analytics.build_report.return_value


@pytest.mark.parametrize("filters", [{"project_id": True}, {"extra": 1}, {"group_id": -1},
                                    {"release_tag": ""}, {"project_id": 2**63}])
def test_invalid_python_filters(modules, filters):
    db, storage, _ = modules
    with pytest.raises(ValueError):
        service.get_report(db, "sample-01", filters)
    storage.load_selection.assert_not_called()


def test_catalog_and_agents(client, modules):
    db, storage, _ = modules
    catalog = example("catalog")
    for path, keys in [("projects", ["projects", "groups"]), ("releases", ["releases"])]:
        response = client.get("/" + path)
        assert response.json() == {k: catalog[k] for k in ["dataset_id", *keys]}
    assert client.get("/releases?project_id=7").json()["releases"] == catalog["releases"]
    assert client.get("/releases?project_id=9").status_code == 404
    assert set(client.get("/agents").json()) == {"meta", "agents", "warnings"}
    storage.load_selection.assert_called_once_with(db, "sample-01", dict.fromkeys(service.FILTER_KEYS))


@pytest.mark.parametrize(("path", "keys"), [
    ("report", None), ("summary", ["summary"]), ("agents", ["agents"]),
    ("projects", ["projects", "groups"]), ("details", ["merge_requests", "files"]),
])
def test_sections(client, path, keys):
    expected = example("report")
    if keys:
        expected = {k: expected[k] for k in ("meta", "warnings", *keys)}
    assert client.get("/analytics/" + path, params=V1).json() == expected


def test_download(client, modules):
    report = modules[2].build_report.return_value
    report["files"][0]["path"] = "код.py"
    response = client.get("/reports/export", params=V1)
    assert response.content == service.export_csv(report)
    assert response.headers["content-type"].startswith("text/csv")
    assert response.headers["content-disposition"] == 'attachment; filename="uc4-report.csv"'
    response = client.get("/reports/export", params={**V1, "format": "json"})
    assert response.json() == report and "код.py" in response.text
    assert response.headers["content-type"] == "application/json"
    assert response.headers["content-disposition"] == 'attachment; filename="uc4-report.json"'


def test_time_zone_and_version_override(client, modules, monkeypatch):
    db, storage, _ = modules
    monkeypatch.delenv("UC4_DATASET_ID")
    assert client.get("/projects").status_code == 503
    result = client.get("/analytics/summary", params={
        "dataset_id": "older", "start": "2026-12-02T03:00:00+03:00", "end": "2026-12-04T00:00:00Z",
    })
    assert result.status_code == 200
    storage.load_selection.assert_called_once_with(db, "older", {
        "project_id": None, "group_id": None, "release_tag": None,
        "start": "2026-12-02T00:00:00Z", "end": "2026-12-04T00:00:00Z",
    })


@pytest.mark.parametrize("query", [
    "project_id=0", "group_id=-1", "project_id=true", "group_id=1&project_id=2",
    "release_tag=v1", "project_id=7&release_tag=%20", "project_id=1&project_id=2",
    "start=2026-01-01T00:00:00Z", "end=2026-01-02T00:00:00Z",
    "start=2026-01-01T00:00:00&end=2026-01-02T00:00:00Z",
    "start=2026-01-02T00:00:00Z&end=2026-01-01T00:00:00Z",
    "project_id=7&release_tag=v1&start=2026-01-01T00:00:00Z&end=2026-01-02T00:00:00Z",
    "dataset_id=", "db_path=private", "token=private", "base_url=private", "format=exe",
])
def test_bad_request(client, query, modules):
    response = client.get("/reports/export?" + query)
    assert response.status_code == 422 and "private" not in response.text
    modules[1].load_selection.assert_not_called()


@pytest.mark.parametrize(("error", "status"), [
    (LookupError, 404), (RuntimeError, 503), (ValueError, 500),
    (KeyError, 500), (IndexError, 500), (TypeError, 500),
])
def test_safe_errors(client, modules, error, status):
    modules[1].load_selection.side_effect = error("private /home/team/token")
    response = client.get("/analytics/report")
    assert response.status_code == status
    assert "private" not in response.text and "/home" not in response.text


def test_missing_database_does_not_create_file(client, tmp_path, monkeypatch):
    missing = tmp_path / "absent.sqlite"
    monkeypatch.setenv("UC4_DB_PATH", str(missing))
    assert client.get("/projects").status_code == 503
    assert not missing.exists()
    monkeypatch.delenv("UC4_DB_PATH")
    assert client.get("/analytics/report").status_code == 503


def test_non_finite_report(client, modules):
    modules[2].build_report.return_value["summary"]["ai_percentage"] = float("nan")
    assert client.get("/analytics/report").status_code == 500
    assert client.get("/reports/export?format=json").status_code == 500


def test_openapi(client):
    paths = client.get("/openapi.json").json()["paths"]
    assert len(paths) == 9
    for operations in paths.values():
        assert set(operations) == {"get"}
        assert set(operations["get"]["responses"]) == {"200", "404", "422", "500", "503"}
    assert {p["name"] for p in paths["/reports/export"]["get"]["parameters"]} == {
        "dataset_id", "format", *service.FILTER_KEYS
    }
