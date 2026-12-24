from __future__ import annotations

from typing import Any


def enrich_files_with_mr_context(report: dict[str, Any]) -> list[dict[str, Any]]:
    """
    Восстанавливает для каждой записи в report['files'] автора, категорию
    и список релевантных тегов релиза по ключу (project_id, mr_id).
    """
    mr_index: dict[tuple[int, int], dict[str, Any]] = {
        (mr["project_id"], mr["mr_id"]): mr for mr in report.get("merge_requests") or []
    }

    enriched: list[dict[str, Any]] = []
    for file_item in report.get("files") or []:
        key = (file_item["project_id"], file_item["mr_id"])
        mr = mr_index.get(key)
        additions = file_item.get("additions")
        deletions = file_item.get("deletions")
        changes = (
            additions + deletions
            if file_item.get("complete") and additions is not None and deletions is not None
            else None
        )
        enriched.append(
            {
                "project_id": file_item["project_id"],
                "mr_id": file_item["mr_id"],
                "path": file_item["path"],
                "additions": additions,
                "deletions": deletions,
                "changes": changes,
                "complete": file_item["complete"],
                "author_id": mr["author_id"] if mr else None,
                "category": mr["category"] if mr else "unknown",
                "release_tags": list(mr["release_tags"]) if mr else [],
            }
        )
    return enriched
