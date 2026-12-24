"""Contract checks for the refresh pipeline, with no network or external DB."""

import json
import subprocess
import sys
from copy import deepcopy
from pathlib import Path
from types import ModuleType
from unittest.mock import Mock, call

import pytest

from reporting.refresh import main, refresh_dataset

ROOT = Path(__file__).resolve().parents[1]
EXAMPLES = ROOT / "examples"
URL = "https://gitlab.example.org"


@pytest.fixture
def shop():
    return {p.stem: json.loads(p.read_text(encoding="utf-8"))
            for p in EXAMPLES.glob("*.json")}


@pytest.fixture
def pipeline(monkeypatch, shop):
    calls = Mock()
    calls.fetch_raw.return_value = shop["raw"]
    calls.measure_snapshot.return_value = shop["measured"]
    calls.normalize_labels.return_value = deepcopy(shop["actors"])
    calls.normalize_snapshot.return_value = shop["snapshot"]
    calls.save_dataset.return_value = "stored-42"
    modules = {
        "gitlab_integration": (),
        "gitlab_integration.client": ("fetch_raw",),
        "analytics": ("measure_snapshot",),
        "database": ("normalize_snapshot", "init_db", "save_dataset"),
        "database.history": ("normalize_labels",),
    }
    for name, functions in modules.items():
        module = ModuleType(name)
        for function in functions:
            setattr(module, function, getattr(calls, function))
        monkeypatch.setitem(sys.modules, name, module)
    return calls


@pytest.fixture
def db(tmp_path):
    return str(tmp_path / "new" / "uc4.sqlite")


def cli(db):
    return ["--db", db, "--labels", str(EXAMPLES / "actors.json")]


ONLINE = ["--base-url", URL, "--project-id", "7",
          "--release-map", str(EXAMPLES / "releases.json")]
OFFLINE = ["--measured", str(EXAMPLES / "measured.json")]


def test_refresh_contract(shop, db, pipeline):
    assert shop["measured"] == shop["snapshot"]
    original = deepcopy(shop)
    session = object()
    # Distinguish the three data stages even on a clean sample.
    pipeline.normalize_snapshot.return_value = normalized = deepcopy(shop["snapshot"])
    dataset_id = refresh_dataset(db, URL, 7, labels=shop["actors"],
                                 release_map=shop["releases"], token="test", session=session)
    assert dataset_id == "stored-42"
    assert pipeline.mock_calls == [
        call.normalize_labels(shop["actors"]),
        call.fetch_raw(URL, 7, token="test", release_map=shop["releases"], session=session),
        call.measure_snapshot(shop["raw"]),
        call.normalize_snapshot(shop["measured"]),
        call.init_db(db),
        call.save_dataset(db, normalized, shop["actors"]),
    ]
    assert pipeline.save_dataset.call_args.args[1] is normalized
    assert pipeline.save_dataset.call_args.args[2] is pipeline.normalize_labels.return_value
    assert shop == original


def test_offline_cli(db, pipeline, shop, monkeypatch, capsys):
    monkeypatch.delenv("GITLAB_TOKEN", raising=False)
    for name in ("analytics", "gitlab_integration.client"):
        monkeypatch.setitem(sys.modules, name, None)

    def check_parent(path):
        assert Path(path).parent.is_dir()

    pipeline.init_db.side_effect = check_parent
    assert main(cli(db) + OFFLINE) == 0
    assert pipeline.mock_calls == [
        call.normalize_labels(shop["actors"]),
        call.normalize_snapshot(shop["measured"]),
        call.init_db(db),
        call.save_dataset(db, shop["snapshot"], shop["actors"]),
    ]
    assert pipeline.save_dataset.call_args.args[2] is pipeline.normalize_labels.return_value
    assert capsys.readouterr().out.strip() == (
        "dataset_id=stored-42 projects=1 merge_requests=6 files=6"
    )


def test_online_cli(db, pipeline, shop, monkeypatch, capsys):
    monkeypatch.setenv("GITLAB_TOKEN", "test-token")
    assert main(cli(db) + ONLINE) == 0
    pipeline.fetch_raw.assert_called_once_with(
        URL, 7, token="test-token", release_map=shop["releases"], session=None
    )
    output = capsys.readouterr()
    assert "dataset_id=stored-42" in output.out
    assert "test-token" not in output.out + output.err


def test_http_with_token_stops_before_fetch_or_write(db, pipeline, shop, monkeypatch, capsys):
    http = "http://gitlab.example.org"
    with pytest.raises(ValueError, match="HTTPS"):
        refresh_dataset(db, http, 7, labels=shop["actors"], release_map={}, token="test-token")
    monkeypatch.setenv("GITLAB_TOKEN", "test-token")
    assert main(cli(db) + ["--base-url", http, *ONLINE[2:]]) == 1
    result = capsys.readouterr()
    assert "HTTPS" in result.err and "test-token" not in result.err
    assert not result.out
    pipeline.fetch_raw.assert_not_called()
    pipeline.init_db.assert_not_called()
    pipeline.save_dataset.assert_not_called()
    assert not Path(db).parent.exists()


def test_http_without_token_is_allowed(db, pipeline, shop):
    refresh_dataset(db, "http://gitlab.example.org", 7, labels=shop["actors"], release_map={})
    assert pipeline.fetch_raw.call_args.kwargs["token"] is None


@pytest.mark.parametrize("stage", [
    "fetch_raw", "measure_snapshot", "normalize_snapshot", "init_db", "save_dataset"
])
def test_stop_on_failure(stage, db, pipeline, monkeypatch, capsys):
    monkeypatch.setenv("GITLAB_TOKEN", "test-token")
    getattr(pipeline, stage).side_effect = RuntimeError("private test-token")
    assert main(cli(db) + ONLINE) == 1
    assert pipeline.mock_calls[-1][0] == stage
    if stage != "save_dataset":
        pipeline.save_dataset.assert_not_called()
    if stage in ("fetch_raw", "measure_snapshot", "normalize_snapshot"):
        pipeline.init_db.assert_not_called()
        assert not Path(db).parent.exists()
    output = capsys.readouterr()
    assert not output.out
    assert output.err and "test-token" not in output.err


@pytest.mark.parametrize("options", [
    [], ONLINE + OFFLINE, OFFLINE + ["--project-id", "7"],
    OFFLINE + ONLINE[-2:], ONLINE[:4], ONLINE[:2] + ONLINE[-2:], ONLINE,
])
def test_cli_rejects_mixed_or_incomplete_arguments(options, db, pipeline, monkeypatch):
    monkeypatch.delenv("GITLAB_TOKEN", raising=False)
    with pytest.raises(SystemExit) as error:
        main(cli(db) + options)
    assert error.value.code == 2
    assert not pipeline.mock_calls


@pytest.mark.parametrize("change", [
    {"project_id": True}, {"project_id": -1}, {"base_url": "gitlab"},
    {"base_url": "https://user:pass@gitlab.example.org"},
    {"base_url": URL + "/api/v4"}, {"base_url": URL + "?token=bad"},
    {"release_map": []}, {"release_map": {"": []}},
    {"release_map": {"v1": [True]}}, {"release_map": {"v1": [0]}},
    {"release_map": {"v1": "1"}}, {"db_path": ""},
])
def test_invalid_config_before_fetch(change, db, shop, pipeline):
    args = dict(db_path=db, base_url=URL, project_id=7,
                labels=shop["actors"], release_map=shop["releases"])
    with pytest.raises(ValueError):
        refresh_dataset(**(args | change))
    assert not pipeline.mock_calls


@pytest.mark.parametrize("options", [ONLINE, OFFLINE])
def test_invalid_labels_before_fetch_or_write(options, db, shop, pipeline, monkeypatch, capsys):
    monkeypatch.setenv("GITLAB_TOKEN", "test-token")
    pipeline.normalize_labels.side_effect = ValueError("private data")
    assert main(cli(db) + options) == 1
    assert pipeline.mock_calls == [call.normalize_labels(shop["actors"])]
    assert not Path(db).parent.exists()
    result = capsys.readouterr()
    assert "--labels" in result.err and "private data" not in result.err
    assert not result.out


def test_empty_release_is_valid(db, pipeline, shop):
    refresh_dataset(db, URL, 7, labels=shop["actors"], release_map={"empty": []})
    assert pipeline.fetch_raw.call_args.kwargs["release_map"] == {"empty": []}


def test_no_id_is_not_success(db, pipeline, capsys):
    pipeline.save_dataset.return_value = ""
    assert main(cli(db) + OFFLINE) == 1
    assert not capsys.readouterr().out


def test_invalid_file(db, pipeline, tmp_path):
    bad = tmp_path / "bad.json"
    bad.write_text("{", encoding="utf-8")
    assert main(cli(db) + ["--measured", str(bad)]) == 1
    pipeline.normalize_labels.assert_called_once()
    pipeline.normalize_snapshot.assert_not_called()
    pipeline.init_db.assert_not_called()


def test_import_has_no_side_effects(tmp_path):
    code = """
import sys
sys.path.insert(0, sys.argv[1])
import reporting.refresh
assert not {'gitlab_integration.client', 'analytics', 'database'} & sys.modules.keys()
"""
    proc = subprocess.run([sys.executable, "-B", "-c", code, str(ROOT)],
                          cwd=tmp_path, check=True, capture_output=True)
    assert not proc.stdout and not proc.stderr
    assert not list(tmp_path.iterdir())
