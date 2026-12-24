from __future__ import annotations

from copy import deepcopy
from typing import Any

from analytics.attribution import index_labels, resolve_actor

METRIC_VERSION = "1.0"
CATEGORY_PRIORITY: tuple[str, str, str] = ("ai", "human", "unknown")


def round_category_shares(
    ai_changes: int,
    human_changes: int,
    unknown_changes: int,
) -> tuple[float | None, float | None, float | None]:
    """
    Округляет три доли до десятых так, чтобы их сумма при положительном
    знаменателе строго равнялась 100.0 % (метод наибольших остатков).
    При равных остатках приоритет: ai -> human -> unknown.
    При нулевом знаменателе возвращает (None, None, None).
    """
    total = ai_changes + human_changes + unknown_changes
    if total == 0:
        return None, None, None

    volumes = {
        "ai": ai_changes,
        "human": human_changes,
        "unknown": unknown_changes,
    }

    tenths: dict[str, int] = {}
    remainders: list[tuple[int, int, str]] = []

    for priority_idx, cat in enumerate(CATEGORY_PRIORITY):
        q, r = divmod(1000 * volumes[cat], total)
        tenths[cat] = q
        remainders.append((-r, priority_idx, cat))

    missing = 1000 - sum(tenths.values())
    remainders.sort()
    for i in range(missing):
        cat = remainders[i][2]
        tenths[cat] += 1

    return (
        tenths["ai"] / 10.0,
        tenths["human"] / 10.0,
        tenths["unknown"] / 10.0,
    )


def _append_unique_warning(
    warnings: list[dict[str, Any]],
    seen: set[tuple[Any, ...]],
    warning: dict[str, Any],
) -> None:
    key = (
        warning.get("code"),
        warning.get("message"),
        warning.get("project_id"),
        warning.get("mr_id"),
        warning.get("path"),
    )
    if key not in seen:
        seen.add(key)
        warnings.append(warning)


def _is_non_negative_int(value: Any) -> bool:
    return type(value) is int and value >= 0


def _normalize_mr_files(mr: dict[str, Any], project_id: int, mr_id: int) -> list[dict[str, Any]]:
    """Проверяет и нормализует список файлов MR, отсортированный по пути."""
    files_by_path: dict[str, dict[str, Any]] = {}
    for file_entry in mr.get("files") or []:
        path = file_entry.get("path")
        if not isinstance(path, str) or not path:
            raise ValueError(f"Некорректный путь файла в MR {project_id}!{mr_id}")

        additions = file_entry.get("additions")
        deletions = file_entry.get("deletions")
        complete = bool(file_entry.get("complete", False))

        if complete:
            if not (_is_non_negative_int(additions) and _is_non_negative_int(deletions)):
                raise ValueError(
                    f"Некорректные счётчики для полного файла {path} в MR {project_id}!{mr_id}"
                )
        else:
            if additions is not None or deletions is not None:
                raise ValueError(
                    f"Неполный файл {path} в MR {project_id}!{mr_id} должен иметь null счётчики"
                )

        normalized_file = {
            "project_id": project_id,
            "mr_id": mr_id,
            "path": path,
            "additions": additions,
            "deletions": deletions,
            "complete": complete,
        }

        if path in files_by_path:
            if files_by_path[path] != normalized_file:
                raise ValueError(
                    f"Конфликт дублирующихся записей пути {path} в MR {project_id}!{mr_id}"
                )
            continue

        files_by_path[path] = normalized_file

    return [files_by_path[p] for p in sorted(files_by_path.keys())]


def _canonical_mr_signature(
    mr: dict[str, Any],
    normalized_files: list[dict[str, Any]],
) -> dict[str, Any]:
    """Каноническое представление MR для сравнения дубликатов по ключу (project_id, mr_id)."""
    return {
        "project_id": mr.get("project_id"),
        "mr_id": mr.get("mr_id"),
        "author_id": mr.get("author_id"),
        "state": mr.get("state"),
        "target_branch": mr.get("target_branch"),
        "created_at": mr.get("created_at"),
        "merged_at": mr.get("merged_at"),
        "web_url": mr.get("web_url"),
        "files_complete": bool(mr.get("files_complete", True)),
        "files": normalized_files,
    }


def build_summary(
    ai_changes: int,
    human_changes: int,
    unknown_changes: int,
    total_mr: int,
    incomplete_files: int,
    incomplete_mr: int,
) -> dict[str, Any]:
    total_changes = ai_changes + human_changes + unknown_changes
    ai_pct, human_pct, unknown_pct = round_category_shares(
        ai_changes, human_changes, unknown_changes
    )
    return {
        "total_changes": total_changes,
        "ai_changes": ai_changes,
        "human_changes": human_changes,
        "unknown_changes": unknown_changes,
        "ai_percentage": ai_pct,
        "human_percentage": human_pct,
        "unknown_percentage": unknown_pct,
        "total_mr": total_mr,
        "incomplete_files": incomplete_files,
        "incomplete_mr": incomplete_mr,
    }


def build_report(selection: dict[str, Any]) -> dict[str, Any]:
    """
    Строит полный аналитический отчёт по переданной выборке selection.json.
    Не изменяет входной словарь и не обращается к внешним ресурсам.
    """
    from analytics.aggregation import (
        build_agents_breakdown,
        build_groups_breakdown,
        build_projects_breakdown,
        build_releases_breakdown,
        build_timeline_breakdown,
    )

    if not isinstance(selection, dict):
        raise ValueError("Ожидался словарь selection")

    snapshot = selection.get("snapshot")
    labels = selection.get("labels")
    filters = selection.get("filters")

    if not isinstance(snapshot, dict) or not isinstance(labels, dict) or not isinstance(filters, dict):
        raise ValueError("В selection отсутствуют обязательные разделы snapshot, labels или filters")

    dataset_id = selection.get("dataset_id")
    captured_at = snapshot.get("captured_at")
    contract_version = snapshot.get("contract_version", "2.0")
    labels_version = labels.get("labels_version")
    simulated = bool(labels.get("simulated", False))

    warnings: list[dict[str, Any]] = []
    seen_warnings: set[tuple[Any, ...]] = set()
    for w in snapshot.get("warnings") or []:
        _append_unique_warning(warnings, seen_warnings, deepcopy(w))

    # Индексируем принадлежность MR к релизам внутри выборки: (project_id, mr_id) -> list[tag]
    mr_release_tags: dict[tuple[int, int], list[str]] = {}
    has_unknown_release_membership = False
    for rel in snapshot.get("releases") or []:
        rel_project_id = rel.get("project_id")
        rel_tag = rel.get("tag")
        if rel.get("membership_known") is False:
            has_unknown_release_membership = True
            continue
        for rel_mr_id in rel.get("mr_ids") or []:
            if type(rel_project_id) is int and type(rel_mr_id) is int and isinstance(rel_tag, str):
                mr_release_tags.setdefault((rel_project_id, rel_mr_id), []).append(rel_tag)

    for key in mr_release_tags:
        mr_release_tags[key] = sorted(set(mr_release_tags[key]))

    indexed_labels = index_labels(labels)
    actor_names: dict[int, str] = {}
    for actor in labels.get("actors") or []:
        aid = actor.get("author_id")
        aname = actor.get("name")
        if type(aid) is int and aid > 0 and isinstance(aname, str) and aname.strip():
            actor_names[aid] = aname.strip()

    ai_changes = 0
    human_changes = 0
    unknown_changes = 0
    total_mr = 0
    incomplete_files = 0
    incomplete_mr = 0

    seen_mrs: dict[tuple[int, int], dict[str, Any]] = {}
    report_mrs: list[dict[str, Any]] = []
    report_files: list[dict[str, Any]] = []
    internal_mr_records: list[dict[str, Any]] = []

    for mr in snapshot.get("merge_requests") or []:
        if mr.get("state") != "merged" or mr.get("target_branch") != "main":
            continue

        project_id = mr.get("project_id")
        mr_id = mr.get("mr_id")
        if type(project_id) is not int or project_id <= 0 or type(mr_id) is not int or mr_id <= 0:
            raise ValueError("Некорректные project_id или mr_id в merge_requests")

        normalized_files = _normalize_mr_files(mr, project_id, mr_id)
        signature = _canonical_mr_signature(mr, normalized_files)

        mr_key = (project_id, mr_id)
        if mr_key in seen_mrs:
            if seen_mrs[mr_key] != signature:
                raise ValueError(
                    f"Конфликт дублирующихся записей MR {project_id}!{mr_id}"
                )
            continue
        seen_mrs[mr_key] = signature

        total_mr += 1
        author_id = mr.get("author_id")
        created_at = mr.get("created_at")

        category, label_source, resolved_name, label_warning = resolve_actor(
            author_id=author_id,
            created_at=created_at,
            indexed_labels=indexed_labels,
        )
        if type(author_id) is int and resolved_name:
            actor_names[author_id] = resolved_name

        if label_warning is not None:
            label_warning["project_id"] = project_id
            label_warning["mr_id"] = mr_id
            _append_unique_warning(warnings, seen_warnings, label_warning)

        mr_files_complete = bool(mr.get("files_complete", True))
        mr_known_changes = 0
        mr_has_complete_file = False
        mr_incomplete_files_count = 0

        for f_rec in normalized_files:
            report_files.append(f_rec)

            if f_rec["complete"]:
                mr_has_complete_file = True
                mr_known_changes += f_rec["additions"] + f_rec["deletions"]
            else:
                mr_incomplete_files_count += 1
                incomplete_files += 1
                _append_unique_warning(
                    warnings,
                    seen_warnings,
                    {
                        "code": "incomplete_diff",
                        "message": "Недоступна часть изменений",
                        "project_id": project_id,
                        "mr_id": mr_id,
                        "path": f_rec["path"],
                    },
                )

        mr_is_complete = mr_files_complete and (mr_incomplete_files_count == 0)
        if not mr_is_complete:
            incomplete_mr += 1
            if not mr_files_complete and not normalized_files:
                _append_unique_warning(
                    warnings,
                    seen_warnings,
                    {
                        "code": "incomplete_diff",
                        "message": "Недоступна часть изменений",
                        "project_id": project_id,
                        "mr_id": mr_id,
                        "path": None,
                    },
                )

        if not mr_is_complete and not mr_has_complete_file:
            mr_changes_out: int | None = None
        else:
            mr_changes_out = mr_known_changes

        if mr_known_changes > 0:
            if category == "ai":
                ai_changes += mr_known_changes
            elif category == "human":
                human_changes += mr_known_changes
            else:
                unknown_changes += mr_known_changes

        mr_out = {
            "project_id": project_id,
            "mr_id": mr_id,
            "author_id": author_id,
            "created_at": created_at,
            "merged_at": mr.get("merged_at"),
            "web_url": mr.get("web_url"),
            "category": category,
            "label_source": label_source,
            "changes": mr_changes_out,
            "complete": mr_is_complete,
            "release_tags": mr_release_tags.get(mr_key, []),
        }
        report_mrs.append(mr_out)

        internal_mr_records.append(
            {
                **mr_out,
                "known_changes": mr_known_changes,
                "incomplete_files_count": mr_incomplete_files_count,
            }
        )

    report_mrs.sort(key=lambda item: (item["project_id"], item["mr_id"]))
    report_files.sort(key=lambda item: (item["project_id"], item["mr_id"], item["path"]))

    summary = build_summary(
        ai_changes=ai_changes,
        human_changes=human_changes,
        unknown_changes=unknown_changes,
        total_mr=total_mr,
        incomplete_files=incomplete_files,
        incomplete_mr=incomplete_mr,
    )

    agents = build_agents_breakdown(
        mr_records=internal_mr_records,
        total_sample_changes=summary["total_changes"],
        actor_names=actor_names,
    )
    projects = build_projects_breakdown(
        snapshot_projects=snapshot.get("projects") or [],
        mr_records=internal_mr_records,
    )
    groups, group_warnings = build_groups_breakdown(
        snapshot_groups=snapshot.get("groups") or [],
        snapshot_projects=snapshot.get("projects") or [],
        mr_records=internal_mr_records,
    )
    releases, release_warnings = build_releases_breakdown(
        snapshot_releases=snapshot.get("releases") or [],
        mr_records=internal_mr_records,
    )
    timeline, timeline_warnings = build_timeline_breakdown(
        mr_records=internal_mr_records,
    )

    for w in (*group_warnings, *release_warnings, *timeline_warnings):
        _append_unique_warning(warnings, seen_warnings, w)

    has_missing_merged_at = any(w.get("code") == "missing_merged_at" for w in warnings)
    has_unknown_parent = any(w.get("code") == "unknown_parent_group" for w in warnings)
    if (
        incomplete_mr > 0
        or has_unknown_release_membership
        or has_missing_merged_at
        or has_unknown_parent
    ):
        status = "partial"
    elif summary["total_changes"] == 0:
        status = "empty"
    else:
        status = "ok"

    return {
        "meta": {
            "dataset_id": dataset_id,
            "captured_at": captured_at,
            "contract_version": contract_version,
            "labels_version": labels_version,
            "metric_version": METRIC_VERSION,
            "simulated": simulated,
            "filters": deepcopy(filters),
            "status": status,
        },
        "summary": summary,
        "agents": agents,
        "projects": projects,
        "groups": groups,
        "releases": releases,
        "timeline": timeline,
        "merge_requests": report_mrs,
        "files": report_files,
        "warnings": warnings,
    }
