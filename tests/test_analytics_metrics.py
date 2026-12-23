from __future__ import annotations

from copy import deepcopy
import json
from pathlib import Path
import pytest

from analytics import build_report
from analytics.attribution import index_labels, resolve_actor
from analytics.metrics import round_category_shares

EXAMPLES_DIR = Path(__file__).resolve().parent.parent / "examples"


def test_build_report_base_sections_match_golden_selection() -> None:
    selection = json.loads((EXAMPLES_DIR / "selection.json").read_text(encoding="utf-8"))
    expected = json.loads((EXAMPLES_DIR / "report.json").read_text(encoding="utf-8"))

    selection_before = deepcopy(selection)
    report = build_report(selection)

    # В PR 2 проверяем meta, summary, merge_requests, files и warnings
    assert report["meta"] == expected["meta"]
    assert report["summary"] == expected["summary"]
    assert report["merge_requests"] == expected["merge_requests"]
    assert report["files"] == expected["files"]
    assert report["warnings"] == expected["warnings"]
    assert selection == selection_before


def test_round_category_shares_largest_remainder_and_tie_breaking() -> None:
    # Три равных объёма -> 33.4 / 33.3 / 33.3 (приоритет ai -> human -> unknown)
    assert round_category_shares(10, 10, 10) == (33.4, 33.3, 33.3)
    # 190 / 300 / 110 из 600 -> 31.7 / 50.0 / 18.3
    assert round_category_shares(190, 300, 110) == (31.7, 50.0, 18.3)
    # Нулевой знаменатель -> три None
    assert round_category_shares(0, 0, 0) == (None, None, None)


def test_resolve_actor_boundaries_and_conflicts() -> None:
    labels = {
        "labels_version": "v2",
        "simulated": False,
        "actors": [
            {
                "author_id": 101,
                "type": "human",
                "name": "Alice",
                "role": "dev",
                "valid_from": "2026-12-01T00:00:00Z",
                "valid_to": "2026-12-10T00:00:00Z",
                "source": "hr-table",
            },
            {
                "author_id": 101,
                "type": "ai",
                "name": "Alice AI",
                "role": "bot",
                "valid_from": "2026-12-10T00:00:00Z",
                "valid_to": None,
                "source": "bot-registry",
            },
            {
                "author_id": 202,
                "type": "ai",
                "name": "Bot 1",
                "role": "bot",
                "valid_from": "2026-12-01T00:00:00Z",
                "valid_to": None,
                "source": "src-1",
            },
            {
                "author_id": 202,
                "type": "human",
                "name": "Bot 2",
                "role": "dev",
                "valid_from": "2026-12-05T00:00:00Z",
                "valid_to": None,
                "source": "src-2",
            },
        ],
    }
    indexed = index_labels(labels)

    # Строго до границы valid_to -> human
    cat1, src1, _, warn1 = resolve_actor(101, "2026-12-09T23:59:59Z", indexed)
    assert (cat1, src1, warn1) == ("human", "hr-table", None)

    # Строго на границе valid_from -> ai
    cat2, src2, _, warn2 = resolve_actor(101, "2026-12-10T00:00:00Z", indexed)
    assert (cat2, src2, warn2) == ("ai", "bot-registry", None)

    # Пробел в истории (до valid_from) -> unknown
    cat3, src3, _, warn3 = resolve_actor(101, "2026-11-30T12:00:00Z", indexed)
    assert (cat3, src3, warn3) == ("unknown", None, None)

    # Отсутствующая дата создания -> unknown
    cat4, src4, _, warn4 = resolve_actor(101, None, indexed)
    assert (cat4, src4, warn4) == ("unknown", None, None)

    # Конфликт двух действующих меток -> unknown + ambiguous_label
    cat5, src5, _, warn5 = resolve_actor(202, "2026-12-06T00:00:00Z", indexed)
    assert cat5 == "unknown"
    assert src5 is None
    assert warn5 is not None and warn5["code"] == "ambiguous_label"


def test_partial_incomplete_mr3_scenario_from_spec() -> None:
    selection = json.loads((EXAMPLES_DIR / "selection.json").read_text(encoding="utf-8"))
    # Потерян diff в !3 -> остаётся 350 известных операций (100 AI, 200 human, 50 unknown) и статус partial
    for mr in selection["snapshot"]["merge_requests"]:
        if mr["mr_id"] == 3:
            mr["files_complete"] = False
            mr["files"] = [
                {
                    "path": "tests/test_api.py",
                    "additions": None,
                    "deletions": None,
                    "complete": False,
                }
            ]

    report = build_report(selection)
    assert report["meta"]["status"] == "partial"
    assert report["summary"]["total_changes"] == 350
    assert report["summary"]["ai_changes"] == 100
    assert report["summary"]["human_changes"] == 200
    assert report["summary"]["unknown_changes"] == 50
    assert report["summary"]["incomplete_files"] == 1
    assert report["summary"]["incomplete_mr"] == 1

    mr3_out = next(m for m in report["merge_requests"] if m["mr_id"] == 3)
    assert mr3_out["complete"] is False
    assert mr3_out["changes"] is None


def test_conflicting_duplicate_file_paths_raises_value_error() -> None:
    selection = json.loads((EXAMPLES_DIR / "selection.json").read_text(encoding="utf-8"))
    selection["snapshot"]["merge_requests"][0]["files"].append(
        {
            "path": "src/api.py",
            "additions": 999,
            "deletions": 0,
            "complete": True,
        }
    )
    with pytest.raises(ValueError):
        build_report(selection)
def test_duplicate_mr_exact_copy_and_conflicting_orders() -> None:
    base_selection = json.loads((EXAMPLES_DIR / "selection.json").read_text(encoding="utf-8"))

    # 1. Точная копия !1 в конце списка учитывается строго один раз (итого 400, AI = 37.5 %)
    exact_dup_selection = deepcopy(base_selection)
    exact_dup_selection["snapshot"]["merge_requests"].append(
        deepcopy(base_selection["snapshot"]["merge_requests"][0])
    )
    report_exact = build_report(exact_dup_selection)
    assert report_exact["summary"]["total_changes"] == 400
    assert report_exact["summary"]["total_mr"] == 4
    assert report_exact["summary"]["ai_percentage"] == 37.5

    # 2. Конфликт дублей по ключу (project_id, mr_id) с другим author_id в обоих порядках -> ValueError
    conflict_forward = deepcopy(base_selection)
    dup_mr = deepcopy(base_selection["snapshot"]["merge_requests"][0])
    dup_mr["author_id"] = 102
    conflict_forward["snapshot"]["merge_requests"].append(dup_mr)

    with pytest.raises(ValueError):
        build_report(conflict_forward)

    conflict_reversed = deepcopy(conflict_forward)
    conflict_reversed["snapshot"]["merge_requests"].reverse()
    with pytest.raises(ValueError):
        build_report(conflict_reversed)


def test_explicit_label_without_source_raises_value_error() -> None:
    selection = json.loads((EXAMPLES_DIR / "selection.json").read_text(encoding="utf-8"))
    selection["labels"]["labels_version"] = "demo-999"
    # Удаляем source у явной метки автора 101
    for actor in selection["labels"]["actors"]:
        if actor["author_id"] == 101:
            del actor["source"]

    with pytest.raises(ValueError):
        build_report(selection)
