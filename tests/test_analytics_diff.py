from __future__ import annotations

from copy import deepcopy
import json
from pathlib import Path
import pytest

from analytics import count_diff_lines, measure_snapshot
from analytics.diff_parser import DiffParseError

EXAMPLES_DIR = Path(__file__).resolve().parent.parent / "examples"


def test_measure_snapshot_matches_golden_example() -> None:
    raw = json.loads((EXAMPLES_DIR / "raw.json").read_text(encoding="utf-8"))
    expected = json.loads((EXAMPLES_DIR / "measured.json").read_text(encoding="utf-8"))

    raw_before = deepcopy(raw)
    actual = measure_snapshot(raw)

    assert actual == expected
    # Входной объект не должен меняться
    assert raw == raw_before


def test_count_diff_lines_two_hunks_empty_added_and_triple_plus() -> None:
    diff = (
        "--- a/src/demo.py\n"
        "+++ b/src/demo.py\n"
        "@@ -1,2 +1,4 @@\n"
        "-old_line()\n"
        "+new_line()\n"
        "+\n"
        "++++not_a_header\n"
        " context_line()\n"
        "@@ -10 +12,2 @@\n"
        " single_context\n"
        "+added_in_second_hunk\n"
        "\\ No newline at end of file\n"
    )
    additions, deletions = count_diff_lines(diff)
    assert additions == 4
    assert deletions == 1


def test_count_diff_lines_truncated_hunk_raises() -> None:
    # В заголовке обещано 3 добавленные строки (+1,3), но фактически только 1
    truncated_diff = (
        "@@ -1,1 +1,3 @@\n"
        "-old\n"
        "+only_one_new\n"
    )
    with pytest.raises(DiffParseError):
        count_diff_lines(truncated_diff)


def test_deleted_file_uses_old_path_and_40_deletions() -> None:
    deleted_lines = "\n".join(f"-line_{i}" for i in range(40))
    raw = {
        "contract_version": "2.0",
        "captured_at": "2026-12-13T10:00:00Z",
        "source": "https://example.org",
        "groups": [],
        "projects": [{"project_id": 7, "name": "Shop", "group_id": None}],
        "releases": [],
        "merge_requests": [
            {
                "project_id": 7,
                "mr_id": 5,
                "author_id": 101,
                "state": "merged",
                "target_branch": "main",
                "created_at": "2026-12-01T08:00:00Z",
                "merged_at": "2026-12-01T10:00:00Z",
                "web_url": None,
                "files_complete": True,
                "files": [
                    {
                        "old_path": "src/legacy.py",
                        "new_path": "src/legacy.py",
                        "diff": f"@@ -1,40 +0,0 @@\n{deleted_lines}\n",
                        "new_file": False,
                        "deleted_file": True,
                        "renamed_file": False,
                        "generated_file": False,
                        "collapsed": False,
                        "too_large": False,
                        "binary": False,
                    }
                ],
                "merge_user_id": 106,
            }
        ],
        "warnings": [],
    }

    measured = measure_snapshot(raw)
    mr = measured["merge_requests"][0]
    assert mr["files_complete"] is True
    assert mr["files"] == [
        {
            "path": "src/legacy.py",
            "additions": 0,
            "deletions": 40,
            "complete": True,
        }
    ]
    assert measured["warnings"] == []


def test_rename_without_changes_and_excluded_binary_and_docs() -> None:
    raw = {
        "contract_version": "2.0",
        "captured_at": "2026-12-13T10:00:00Z",
        "source": "https://example.org",
        "groups": [],
        "projects": [{"project_id": 7, "name": "Shop", "group_id": None}],
        "releases": [],
        "merge_requests": [
            {
                "project_id": 7,
                "mr_id": 10,
                "author_id": 102,
                "state": "merged",
                "target_branch": "main",
                "created_at": "2026-12-01T08:00:00Z",
                "merged_at": "2026-12-01T10:00:00Z",
                "web_url": None,
                "files_complete": True,
                "files": [
                    {
                        "old_path": "src/old_name.py",
                        "new_path": "src/new_name.py",
                        "diff": "",
                        "new_file": False,
                        "deleted_file": False,
                        "renamed_file": True,
                        "generated_file": False,
                        "collapsed": False,
                        "too_large": False,
                        "binary": False,
                    },
                    {
                        "old_path": "assets/logo.png",
                        "new_path": "assets/logo.png",
                        "diff": None,
                        "new_file": True,
                        "deleted_file": False,
                        "renamed_file": False,
                        "generated_file": False,
                        "collapsed": False,
                        "too_large": False,
                        "binary": True,
                    },
                    {
                        "old_path": "README.md",
                        "new_path": "README.md",
                        "diff": "@@ -0,0 +1,1 @@\n+hello\n",
                        "new_file": True,
                        "deleted_file": False,
                        "renamed_file": False,
                        "generated_file": False,
                        "collapsed": False,
                        "too_large": False,
                        "binary": False,
                    },
                ],
                "merge_user_id": 106,
            }
        ],
        "warnings": [],
    }

    measured = measure_snapshot(raw)
    mr = measured["merge_requests"][0]
    # Исключённые файлы не снижают полноту MR
    assert mr["files_complete"] is True
    assert mr["files"] == [
        {
            "path": "src/new_name.py",
            "additions": 0,
            "deletions": 0,
            "complete": True,
        }
    ]
    codes = [(w["code"], w["path"]) for w in measured["warnings"]]
    assert ("excluded_file", "assets/logo.png") in codes
    assert ("excluded_file", "README.md") in codes


def test_incomplete_diff_and_empty_diff_without_rename() -> None:
    raw = {
        "contract_version": "2.0",
        "captured_at": "2026-12-13T10:00:00Z",
        "source": "https://example.org",
        "groups": [],
        "projects": [{"project_id": 7, "name": "Shop", "group_id": None}],
        "releases": [],
        "merge_requests": [
            {
                "project_id": 7,
                "mr_id": 11,
                "author_id": 103,
                "state": "merged",
                "target_branch": "main",
                "created_at": "2026-12-01T08:00:00Z",
                "merged_at": "2026-12-01T10:00:00Z",
                "web_url": None,
                "files_complete": False,
                "files": [
                    {
                        "old_path": "src/huge.py",
                        "new_path": "src/huge.py",
                        "diff": "@@ -0,0 +1,1 @@\n+a\n",
                        "new_file": False,
                        "deleted_file": False,
                        "renamed_file": False,
                        "generated_file": False,
                        "collapsed": False,
                        "too_large": True,
                        "binary": False,
                    },
                    {
                        "old_path": "src/empty_diff.py",
                        "new_path": "src/empty_diff.py",
                        "diff": "",
                        "new_file": False,
                        "deleted_file": False,
                        "renamed_file": False,
                        "generated_file": False,
                        "collapsed": False,
                        "too_large": False,
                        "binary": False,
                    },
                    {
                        "old_path": "src/ok.py",
                        "new_path": "src/ok.py",
                        "diff": "@@ -0,0 +1,2 @@\n+x = 1\n+y = 2\n",
                        "new_file": True,
                        "deleted_file": False,
                        "renamed_file": False,
                        "generated_file": False,
                        "collapsed": False,
                        "too_large": False,
                        "binary": False,
                    },
                ],
                "merge_user_id": 106,
            }
        ],
        "warnings": [],
    }

    measured = measure_snapshot(raw)
    mr = measured["merge_requests"][0]
    assert mr["files_complete"] is False
    assert mr["files"] == [
        {
            "path": "src/huge.py",
            "additions": None,
            "deletions": None,
            "complete": False,
        },
        {
            "path": "src/empty_diff.py",
            "additions": None,
            "deletions": None,
            "complete": False,
        },
        {
            "path": "src/ok.py",
            "additions": 2,
            "deletions": 0,
            "complete": True,
        },
    ]
    incomplete_paths = [w["path"] for w in measured["warnings"] if w["code"] == "incomplete_diff"]
    assert incomplete_paths == ["src/huge.py", "src/empty_diff.py"]
def test_count_diff_lines_preserves_form_feed_inside_line() -> None:
    assert count_diff_lines("@@ -0,0 +1 @@\n+# heading\f+more\n") == (1, 0)


def test_rename_with_missing_diff_none_marks_incomplete() -> None:
    raw = {
        "contract_version": "2.0",
        "captured_at": "2026-12-13T10:00:00Z",
        "source": "https://example.org",
        "groups": [],
        "projects": [{"project_id": 7, "name": "Shop", "group_id": None}],
        "releases": [],
        "merge_requests": [
            {
                "project_id": 7,
                "mr_id": 12,
                "author_id": 102,
                "state": "merged",
                "target_branch": "main",
                "created_at": "2026-12-01T08:00:00Z",
                "merged_at": "2026-12-01T10:00:00Z",
                "web_url": None,
                "files_complete": True,
                "files": [
                    {
                        "old_path": "src/old_missing.py",
                        "new_path": "src/new_missing.py",
                        "diff": None,
                        "new_file": False,
                        "deleted_file": False,
                        "renamed_file": True,
                        "generated_file": False,
                        "collapsed": False,
                        "too_large": False,
                        "binary": False,
                    }
                ],
                "merge_user_id": 106,
            }
        ],
        "warnings": [],
    }

    measured = measure_snapshot(raw)
    mr = measured["merge_requests"][0]
    assert mr["files_complete"] is False
    assert mr["files"] == [
        {
            "path": "src/new_missing.py",
            "additions": None,
            "deletions": None,
            "complete": False,
        }
    ]
    assert any(
        w["code"] == "incomplete_diff" and w["path"] == "src/new_missing.py"
        for w in measured["warnings"]
    )
