import json
import sys
from copy import deepcopy
from datetime import date
from pathlib import Path
from types import ModuleType
from unittest.mock import Mock

import pytest
from streamlit.testing.v1 import AppTest

from interface.charts import timeline_figure
from interface.filters import make_filters, number, percent, select_details, valid_url


ROOT = Path(__file__).resolve().parents[1]


def example(name):
    return json.loads((ROOT / "examples" / f"{name}.json").read_text(encoding="utf-8"))


def app():
    return AppTest.from_file(str(ROOT / "app.py"), default_timeout=35).run()


@pytest.fixture
def service(monkeypatch):
    monkeypatch.setenv("UC4_DEMO", "0")
    monkeypatch.setenv("UC4_DB_PATH", "demo.sqlite")
    monkeypatch.setenv("UC4_DATASET_ID", "sample-01")
    reporting = ModuleType("reporting")
    reporting.service = Mock()
    monkeypatch.setitem(sys.modules, "reporting", reporting)
    catalog = example("catalog")
    catalog["projects"].append({"project_id": 8, "name": "Test", "group_id": None})
    reporting.service.get_catalog.return_value = catalog
    reporting.service.get_report.return_value = example("report")
    reporting.service.export_csv.return_value = b"fixture"
    return reporting.service


def test_dates_and_filters():
    d = date(2026, 12, 31)
    filters = make_filters(days=(d, d))
    assert filters["start"] == "2026-12-31T00:00:00Z"
    assert filters["end"] == "2027-01-01T00:00:00Z"
    assert make_filters(7, tag="v1") == example("filters")
    for args in [dict(project_id=7, group_id=2), dict(tag="x"), dict(days=(d,)),
                 dict(project_id=7, tag="v1", days=(d, d)), dict(days=(d, date(2026, 1, 1)))]:
        with pytest.raises(ValueError):
            make_filters(**args)


def test_values_and_links():
    assert percent(None) == "—" and percent(0) == "0 %"
    assert number(1234.5) == "1 234,5"
    assert valid_url("https://gitlab.example.org/demo/!1")
    assert not any(valid_url(s) for s in (
        None, "file:///test", "javascript:void(0)", "http://", "https://[", "https://a:b"))


def test_details_and_matching_project():
    report = example("report")
    records, files = select_details(report, "ai", None, "")
    assert [r["mr_id"] for r in records] == [1, 3]
    assert len(files) == 2
    report["files"].append(dict(files[0], project_id=8, path="foreign.py"))
    report["merge_requests"].append(dict(records[0], project_id=8, category="human"))
    records, files = select_details(report, "ai", 101, "")
    assert len(records) == 1 and len(files) == 1
    assert files[0]["path"] == "src/api.py"
    assert select_details(report, "ai", None, "foreign") == ([], [])


def test_chart_preserves_gaps():
    fig = timeline_figure([{"date": "2026-12-03", "ai_percentage": 0},
                           {"date": "2026-12-01", "ai_percentage": 30}])
    assert list(fig.data[0].y) == [30, None, 0]


def test_demo_all_pages(monkeypatch, service):
    monkeypatch.setenv("UC4_DEMO", "1")
    view = app()
    assert not view.exception
    view.button(key="show_ai").click().run()
    assert not view.exception
    assert view.dataframe[0].value["MR"].tolist() == ["!1", "!3"]
    view.button(key="nav_smart_toy").click().run()
    assert not view.exception
    view.button(key="agent_101").click().run()
    assert not view.exception
    assert view.dataframe[0].value["MR"].tolist() == ["!1"]
    assert view.dataframe[1].value.iloc[0]["Добавлено"] == "80"
    assert view.dataframe[1].value.iloc[0]["Удалено"] == "20"
    for key in ["nav_folder_open", "nav_sell", "nav_dashboard"]:
        view.button(key=key).click().run()
        assert not view.exception
    assert not service.mock_calls


def test_service_local_search_and_export(service, monkeypatch):
    view = app()
    assert not view.exception
    view.button(key="show_ai").click().run()
    view.text_input(key="detail_path").input("src/api").run()
    assert not view.exception
    assert len(view.dataframe[0].value) == 1
    assert len(service.export_csv.call_args.args[0]["merge_requests"]) == 4
    service.export_csv.assert_called_once()
    service.get_report.assert_called_once_with("demo.sqlite", "sample-01", make_filters())
    service.get_catalog.assert_called_once()
    monkeypatch.setenv("UC4_DATASET_ID", "next")
    view.run()
    assert service.get_catalog.call_count == service.get_report.call_count == 2
    assert view.session_state.page == "Обзор"
    assert not view.exception


def test_change_project_and_retry(service):
    view = app()
    view.selectbox(key="scope").select(("project_id", 7)).run()
    view.selectbox(key="mode").select("Релиз").run()
    assert view.selectbox(key="tag").value == "v1"
    assert service.get_report.call_count == 1
    next(b for b in view.button if b.label == "Применить").click().run()
    assert service.get_report.call_args.args[-1] == example("filters")
    view.selectbox(key="scope").select(("project_id", 8)).run()
    assert view.selectbox(key="mode").value == "Вся история"
    service.get_report.side_effect = RuntimeError("private message")
    next(b for b in view.button if b.label == "Применить").click().run()
    assert not view.exception and view.error and "private" not in view.error[0].value
    assert "report" not in view.session_state and "csv" not in view.session_state
    service.get_report.side_effect = None
    next(b for b in view.button if b.label == "Повторить").click().run()
    assert service.get_report.call_args.args[-1] == make_filters(8)
    assert not view.exception and not view.error


def test_release_shortcuts_refresh_report_and_csv(service):
    versions = service.get_catalog.return_value["releases"]
    versions.append(dict(versions[0], tag="v2"))
    service.export_csv.side_effect = [b"all", b"v1", b"v2", b"project"]
    view = app()
    for tag in ("v1", "v2"):
        view.button(key="nav_sell").click().run()
        view.button(key=f"release_7_{tag}").click().run()
        assert not view.exception and not view.error
        assert view.session_state.page == "Обзор"
        assert view.selectbox(key="scope").value == ("project_id", 7)
        assert view.selectbox(key="mode").value == "Релиз"
        assert view.selectbox(key="tag").value == tag
        assert service.get_report.call_args.args[-1] == make_filters(7, tag=tag)
        assert view.session_state.csv == tag.encode()
    view.button(key="nav_sell").click().run()
    next(b for b in view.button if b.label == "Показать всю историю проекта").click().run()
    assert service.get_report.call_args.args[-1] == make_filters(7)
    assert view.session_state.csv == b"project"
    assert view.selectbox(key="mode").value == "Вся история"
    service.get_catalog.assert_called_once()


def test_same_release_tag_in_two_projects(service):
    versions = service.get_catalog.return_value["releases"]
    versions.append(dict(versions[0], project_id=8))
    view = app()
    view.button(key="nav_sell").click().run()
    view.selectbox(key="release_choice").select((8, "v1")).run()
    service.get_report.assert_called_once()
    next(b for b in view.button if b.label == "Открыть релиз").click().run()
    assert not view.exception and not view.error
    assert service.get_report.call_args.args[-1] == make_filters(8, tag="v1")
    assert view.selectbox(key="scope").value == ("project_id", 8)


def test_partial_and_export_failure(service):
    report = deepcopy(service.get_report.return_value)
    report["meta"]["status"] = "partial"
    report["summary"].update(incomplete_mr=1, incomplete_files=1)
    report["warnings"] = [{"message": "Нет diff", "mr_id": 3, "project_id": 7}]
    service.get_report.return_value = report
    service.export_csv.side_effect = RuntimeError()
    view = app()
    assert not view.exception
    assert any("Неполных MR — 1" in w.value for w in view.warning)
    assert any("Нет diff" in t.value for t in view.text)
    assert "report" in view.session_state and "csv" not in view.session_state
    service.export_csv.side_effect = None
    next(b for b in view.button if b.label == "Повторить экспорт").click().run()
    assert not view.exception and "csv" in view.session_state
    service.get_report.assert_called_once()


def test_scope_and_reset(service):
    view = app()
    view.selectbox(key="scope").select(("group_id", 2)).run()
    next(b for b in view.button if b.label == "Применить").click().run()
    assert service.get_report.call_args.args[-1] == make_filters(group_id=2)
    next(b for b in view.button if b.label == "Сбросить").click().run()
    assert not view.exception
    assert service.get_report.call_args.args[-1] == make_filters()
    assert view.selectbox(key="scope").value == ("all", None)


def test_clear_author_and_select_second_mr(service):
    view = app()
    view.button(key="show_ai").click().run()
    view.selectbox(key="detail_author").select(101).run()
    assert len(view.dataframe[0].value) == 1
    view.selectbox(key="detail_author").select(None).run()
    assert len(view.dataframe[0].value) == 2
    view.selectbox(key="detail_mr").select((7, 3)).run()
    assert view.dataframe[1].value.iloc[0]["Файл"] == "tests/test_api.py"
    service.get_report.assert_called_once()


@pytest.mark.parametrize("count, expected", [(0, "не найдены"), (1, "равен нулю")])
def test_zero_states(service, count, expected):
    report = service.get_report.return_value
    report["meta"]["status"] = "empty"
    report["summary"].update(total_changes=0, total_mr=count)
    for category in ("ai", "human", "unknown"):
        report["summary"][category + "_changes"] = 0
        report["summary"][category + "_percentage"] = None
    report["timeline"] = []
    view = app()
    assert not view.exception and any(expected in x.value for x in view.info)
    assert not view.get("plotly_chart")


def test_missing_agent_breakdown_keeps_ai_drilldown(service):
    report = service.get_report.return_value
    report["agents"] = []
    view = app()
    assert not view.exception
    facts = next(item.proto.body for item in view.get("html") if 'class="facts"' in item.proto.body)
    assert "AI-агенты" not in facts
    view.button(key="nav_smart_toy").click().run()
    assert any("Разбивка по агентам пока недоступна" in item.value for item in view.info)
    view.button(key="agents_show_ai").click().run()
    assert not view.exception
    assert view.dataframe[0].value["MR"].tolist() == ["!1", "!3"]
    service.get_report.assert_called_once()


def test_no_ai_records(service):
    report = service.get_report.return_value
    report["agents"] = []
    report["summary"].update(ai_changes=0, ai_percentage=0, human_changes=350,
                             human_percentage=87.5)
    for mr in report["merge_requests"]:
        if mr["category"] == "ai":
            mr["category"] = "human"
    view = app()
    view.button(key="nav_smart_toy").click().run()
    assert not view.exception
    assert any("нет размеченных AI-агентов" in item.value for item in view.info)


def test_same_agent_names_stay_distinct(service):
    for agent in service.get_report.return_value["agents"]:
        agent["name"] = "Agent"
    view = app()
    view.button(key="nav_smart_toy").click().run()
    for identity in (101, 103):
        assert any(f"Agent · ID {identity}" in row.value for row in view.text)
    view.button(key="agent_103").click().run()
    assert not view.exception
    choices = view.selectbox(key="detail_author").options
    assert len(choices) == len(set(choices))
    assert "Agent · ID 103" in choices and "Agent · ID 101" in choices
    assert view.dataframe[0].value["MR"].tolist() == ["!3"]
    view.selectbox(key="detail_author").select(101).run()
    assert view.dataframe[0].value["MR"].tolist() == ["!1"]


def test_missing_settings(monkeypatch):
    for name in ("UC4_DB_PATH", "UC4_DATASET_ID", "UC4_DEMO"):
        monkeypatch.delenv(name, raising=False)
    view = app()
    assert "UC4_DB_PATH" in view.info[0].value
    assert not view.exception and "report" not in view.session_state
