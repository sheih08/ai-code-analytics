import csv
import json
from collections import Counter
from copy import deepcopy
from io import StringIO
from pathlib import Path

import pytest

from reporting.export import export_json
from reporting.service import export_csv


@pytest.fixture
def report():
    path = Path(__file__).resolve().parents[1] / "examples" / "report.json"
    return json.loads(path.read_text(encoding="utf-8"))


def rows(report):
    result = export_csv(report)
    assert result.startswith(b"\xef\xbb\xbf")
    reader = csv.DictReader(StringIO(result.decode("utf-8-sig"), newline=""))
    assert set(reader.fieldnames) == set(
        "dataset_id contract_version labels_version metric_version status project_id mr_id "
        "author_id category label_source merged_at release_tags path additions deletions "
        "complete web_url mr_complete filters".split()
    )
    return list(reader)


def test_shop_csv(report):
    original = deepcopy(report)
    data = rows(report)
    assert len(data) == 4
    assert {r["mr_id"] for r in data if r["category"] == "ai"} == {"1", "3"}
    totals = Counter()
    for r in data:
        assert json.loads(r["filters"]) == report["meta"]["filters"]
        assert r["dataset_id"] == "sample-01"
        totals[r["category"]] += int(r["additions"]) + int(r["deletions"])
    assert totals == {"ai": 150, "human": 200, "unknown": 50}
    assert data[-1]["deletions"] == "0" and data[-1]["label_source"] == ""
    assert report == original


@pytest.mark.parametrize("prefix", ["=", "+", "-", "@", "  =", "\t", "\r", "\n"])
def test_formula_and_quoting(report, prefix):
    path = prefix + 'код, "тест"\nфайл.py'
    report["files"][0]["path"] = path
    report["merge_requests"][0].update(label_source="@source", release_tags=["я", "а"])
    record = rows(report)[0]
    assert record["path"] == "'" + path
    assert record["label_source"] == "'@source"
    assert json.loads(record["release_tags"]) == ["а", "я"]
    assert report["merge_requests"][0]["release_tags"] == ["я", "а"]
    assert json.loads(export_json(report)) == report


def test_multiple_projects_and_files(report):
    mr, file = report["merge_requests"][0], report["files"][0]
    report["merge_requests"].append(dict(mr, project_id=8, author_id=888))
    report["files"].extend([dict(file, path="ещё.py"), dict(file, project_id=8)])
    result = rows(report)
    assert len(result) == 6
    assert result[-1]["author_id"] == "888" and result[-1]["project_id"] == "8"
    assert [r["path"] for r in result[:2]] == ["src/api.py", "ещё.py"]


def test_missing_values_and_empty_report(report):
    report["files"].pop()
    report["merge_requests"][-1].update(complete=False, author_id=None)
    report["files"][0].update(additions=None, deletions=None, complete=False)
    data = rows(report)
    assert len(data) == 4
    assert data[0]["additions"] == data[0]["deletions"] == ""
    assert data[0]["complete"] == "False" and data[0]["mr_complete"] == "True"
    assert data[-1]["path"] == data[-1]["author_id"] == data[-1]["additions"] == ""
    assert data[-1]["mr_complete"] == data[-1]["complete"] == "False"
    report.update(merge_requests=[], files=[])
    assert rows(report) == []


@pytest.mark.parametrize("value", [float("nan"), float("inf"), -float("inf")])
def test_strict_json(report, value):
    report["summary"]["ai_percentage"] = value
    with pytest.raises(ValueError):
        export_json(report)
