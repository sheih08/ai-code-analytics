"""Проверка экрана на общей сборке без подключения к GitLab."""

import csv
import io
import json
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

ROOT = Path(__file__).resolve().parents[1]


@pytest.mark.skipif(
    not all((ROOT / name).is_dir() for name in ("database", "analytics", "reporting", "api")),
    reason="Для общей проверки нужны все модули команды",
)
def test_interface_matches_api_and_csv_after_drilldown(tmp_path, monkeypatch):
    from fastapi.testclient import TestClient

    from database import init_db, normalize_snapshot, save_dataset

    def example(name):
        return json.loads((ROOT / "examples" / f"{name}.json").read_text(encoding="utf-8"))

    path = str(tmp_path / "shop.sqlite")
    init_db(path)
    dataset = save_dataset(path, normalize_snapshot(example("measured")), example("actors"))
    monkeypatch.setenv("UC4_DEMO", "0")
    monkeypatch.setenv("UC4_DB_PATH", path)
    monkeypatch.setenv("UC4_DATASET_ID", dataset)
    from api.main import app

    params = {"project_id": 7, "release_tag": "v1"}
    with TestClient(app) as client:
        report = client.get("/analytics/report", params=params)
        export = client.get("/reports/export", params=params)
    assert report.status_code == export.status_code == 200
    expected = example("report")
    expected["meta"]["dataset_id"] = dataset
    assert report.json() == expected

    view = AppTest.from_file(str(ROOT / "app.py"), default_timeout=35).run()
    view.button(key="nav_sell").click().run()
    view.button(key="release_7_v1").click().run()
    assert not view.exception and not view.error
    assert view.session_state.report == expected
    view.button(key="show_ai").click().run()
    assert view.dataframe[0].value["MR"].tolist() == ["!1", "!3"]
    view.selectbox(key="detail_author").select(101).run()
    assert not view.exception and not view.error
    assert view.dataframe[0].value["MR"].tolist() == ["!1"]
    assert view.session_state.csv == export.content
    rows = csv.DictReader(io.StringIO(export.content.decode("utf-8-sig")))
    assert {int(row["mr_id"]) for row in rows} == {1, 2, 3, 4}
