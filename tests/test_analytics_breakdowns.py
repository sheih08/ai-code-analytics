from __future__ import annotations

from copy import deepcopy
import json
from pathlib import Path

from analytics import build_report
from analytics.details import enrich_files_with_mr_context

EXAMPLES_DIR = Path(__file__).resolve().parent.parent / "examples"

def test_full_build_report_matches_golden_report_completely() -> None:
    selection = json.loads((EXAMPLES_DIR / "selection.json").read_text(encoding="utf-8"))
    expected = json.loads((EXAMPLES_DIR / "report.json").read_text(encoding="utf-8"))

    selection_before = deepcopy(selection)
    actual = build_report(selection)

    assert actual == expected
    assert selection == selection_before

def test_nested_groups_denominator_not_average_of_percentages() -> None:
    # Пример из ТЗ: проект A (1 AI из 1 = 100%) и проект B (0 AI из 99 = 0%).
    # Для родительской группы верно 1.0%, а не среднее 50%.
    selection = {
        "dataset_id": "nested-01",
        "filters": {
            "project_id": None,
            "group_id": 10,
            "release_tag": None,
            "start": None,
            "end": None,
        },
        "snapshot": {
            "contract_version": "2.0",
            "captured_at": "2026-12-20T10:00:00Z",
            "source": "https://example.org",
            "groups": [
                {"group_id": 10, "name": "Root", "parent_id": None},
                {"group_id": 20, "name": "Child", "parent_id": 10},
            ],
            "projects": [
                {"project_id": 1, "name": "Alpha", "group_id": 10},
                {"project_id": 2, "name": "Beta", "group_id": 20},
            ],
            "releases": [],
            "merge_requests": [
                {
                    "project_id": 1,
                    "mr_id": 1,
                    "author_id": 101,
                    "state": "merged",
                    "target_branch": "main",
                    "created_at": "2026-12-01T08:00:00Z",
                    "merged_at": "2026-12-01T10:00:00Z",
                    "web_url": None,
                    "files_complete": True,
                    "files": [{"path": "a.py", "additions": 1, "deletions": 0, "complete": True}],
                    "merge_user_id": 106,
                },
                {
                    "project_id": 2,
                    "mr_id": 1,  # Совпадающий локальный mr_id в другом проекте
                    "author_id": 102,
                    "state": "merged",
                    "target_branch": "main",
                    "created_at": "2026-12-01T09:00:00Z",
                    "merged_at": "2026-12-01T11:00:00Z",
                    "web_url": None,
                    "files_complete": True,
                    "files": [{"path": "b.py", "additions": 99, "deletions": 0, "complete": True}],
                    "merge_user_id": 106,
                },
            ],
            "warnings": [],
        },
        "labels": {
            "labels_version": "v1",
            "simulated": True,
            "actors": [
                {
                    "author_id": 101,
                    "type": "ai",
                    "name": "",  # Пустое имя -> должно подставиться "Agent 101"
                    "role": "bot",
                    "valid_from": "2026-01-01T00:00:00Z",
                    "valid_to": None,
                    "source": "v1",
                },
                {
                    "author_id": 102,
                    "type": "human",
                    "name": "Dev",
                    "role": "dev",
                    "valid_from": "2026-01-01T00:00:00Z",
                    "valid_to": None,
                    "source": "v1",
                },
            ],
        },
    }

    report = build_report(selection)
    assert report["summary"]["total_changes"] == 100
    assert report["summary"]["ai_percentage"] == 1.0
    assert report["summary"]["human_percentage"] == 99.0

    root_group = next(g for g in report["groups"] if g["group_id"] == 10)
    assert root_group["summary"]["total_changes"] == 100
    assert root_group["summary"]["ai_percentage"] == 1.0

    child_group = next(g for g in report["groups"] if g["group_id"] == 20)
    assert child_group["summary"]["total_changes"] == 99
    assert child_group["summary"]["ai_percentage"] == 0.0

    assert report["agents"] == [
        {
            "author_id": 101,
            "name": "Agent 101",
            "changes": 1,
            "share_of_total": 1.0,
            "total_mr": 1,
        }
    ]

def test_overlapping_releases_unknown_membership_and_missing_merged_at() -> None:
    selection = json.loads((EXAMPLES_DIR / "selection.json").read_text(encoding="utf-8"))
    # Добавляем второй релиз v2, пересекающийся с v1 по MR !1, и релиз v3 с неизвестным составом
    selection["snapshot"]["releases"].extend(
        [
            {
                "project_id": 7,
                "tag": "v2",
                "released_at": "2026-12-10T10:00:00Z",
                "mr_ids": [1],
                "membership_known": True,
            },
            {
                "project_id": 7,
                "tag": "v3",
                "released_at": "2026-12-11T10:00:00Z",
                "mr_ids": [],
                "membership_known": False,
            },
        ]
    )
    # У MR !4 убираем merged_at -> должен остаться в сводке (400), но выпасть из timeline
    for mr in selection["snapshot"]["merge_requests"]:
        if mr["mr_id"] == 4:
            mr["merged_at"] = None

    report = build_report(selection)

    # Общая сводка учитывает !1 один раз -> всё равно 400
    assert report["summary"]["total_changes"] == 400
    assert report["meta"]["status"] == "partial"

    # В releases есть v1 (400) и v2 (100), а v3 пропущен с предупреждением unknown_membership
    assert [r["tag"] for r in report["releases"]] == ["v1", "v2"]
    v2 = next(r for r in report["releases"] if r["tag"] == "v2")
    assert v2["summary"]["total_changes"] == 100

    # В timeline осталось 3 дня (2026-12-04 выпал из-за missing_merged_at)
    assert [d["date"] for d in report["timeline"]] == [
        "2026-12-01",
        "2026-12-02",
        "2026-12-03",
    ]
    warning_codes = {w["code"] for w in report["warnings"]}
    assert "unknown_membership" in warning_codes
    assert "missing_merged_at" in warning_codes

    # Проверка детализации файлов
    enriched = enrich_files_with_mr_context(report)
    mr1_file = next(f for f in enriched if f["mr_id"] == 1)
    assert mr1_file["release_tags"] == ["v1", "v2"]
    assert mr1_file["category"] == "ai"
