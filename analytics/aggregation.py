from __future__ import annotations

from decimal import Decimal, ROUND_HALF_UP
from typing import Any

from analytics.attribution import parse_utc_timestamp
from analytics.metrics import build_summary, round_category_shares

def _round_half_up_tenths(numerator: int, denominator: int) -> float | None:
    """Округляет долю в процентах до десятых с половиной вверх (ROUND_HALF_UP)."""
    if denominator == 0:
        return None
    pct = (Decimal(numerator) * Decimal(100)) / Decimal(denominator)
    return float(pct.quantize(Decimal("0.1"), rounding=ROUND_HALF_UP))

def _empty_bucket() -> dict[str, int]:
    return {
        "ai": 0,
        "human": 0,
        "unknown": 0,
        "total_mr": 0,
        "incomplete_files": 0,
        "incomplete_mr": 0,
    }

def _accumulate_mr(bucket: dict[str, int], mr_item: dict[str, Any]) -> None:
    bucket["total_mr"] += 1
    if not mr_item["complete"]:
        bucket["incomplete_mr"] += 1
    bucket["incomplete_files"] += mr_item["incomplete_files_count"]

    known_changes = mr_item["known_changes"]
    category = mr_item["category"]
    if known_changes > 0:
        if category == "ai":
            bucket["ai"] += known_changes
        elif category == "human":
            bucket["human"] += known_changes
        else:
            bucket["unknown"] += known_changes

def _bucket_to_summary(bucket: dict[str, int]) -> dict[str, Any]:
    return build_summary(
        ai_changes=bucket["ai"],
        human_changes=bucket["human"],
        unknown_changes=bucket["unknown"],
        total_mr=bucket["total_mr"],
        incomplete_files=bucket["incomplete_files"],
        incomplete_mr=bucket["incomplete_mr"],
    )

def build_agents_breakdown(
    mr_records: list[dict[str, Any]],
    total_sample_changes: int,
    actor_names: dict[int, str],
) -> list[dict[str, Any]]:
    """
    Формирует список AI-агентов (agents[]).
    Знаменатель для share_of_total — весь известный объём выборки.
    """
    by_agent: dict[int, dict[str, Any]] = {}

    for mr in mr_records:
        if mr["category"] != "ai":
            continue
        author_id = mr["author_id"]
        if type(author_id) is not int or author_id <= 0:
            continue

        entry = by_agent.setdefault(
            author_id,
            {
                "author_id": author_id,
                "name": actor_names.get(author_id) or f"Agent {author_id}",
                "changes": 0,
                "total_mr": 0,
            },
        )
        entry["changes"] += mr["known_changes"]
        entry["total_mr"] += 1

    result: list[dict[str, Any]] = []
    for author_id, entry in by_agent.items():
        result.append(
            {
                "author_id": author_id,
                "name": entry["name"],
                "changes": entry["changes"],
                "share_of_total": _round_half_up_tenths(
                    entry["changes"], total_sample_changes
                ),
                "total_mr": entry["total_mr"],
            }
        )

    # Сортировка: по убыванию объёма изменений, затем по возрастанию author_id
    result.sort(key=lambda item: (-item["changes"], item["author_id"]))
    return result

def build_projects_breakdown(
    snapshot_projects: list[dict[str, Any]],
    mr_records: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """Формирует сводки по проектам (projects[])."""
    project_names: dict[int, str] = {}
    buckets: dict[int, dict[str, int]] = {}

    for proj in snapshot_projects:
        pid = proj.get("project_id")
        if type(pid) is int and pid > 0:
            project_names[pid] = proj.get("name") or f"Project {pid}"
            buckets[pid] = _empty_bucket()

    for mr in mr_records:
        pid = mr["project_id"]
        if pid not in buckets:
            project_names.setdefault(pid, f"Project {pid}")
            buckets[pid] = _empty_bucket()
        _accumulate_mr(buckets[pid], mr)

    result: list[dict[str, Any]] = []
    for pid in sorted(buckets.keys()):
        result.append(
            {
                "project_id": pid,
                "name": project_names[pid],
                "summary": _bucket_to_summary(buckets[pid]),
            }
        )
    return result

def build_groups_breakdown(
    snapshot_groups: list[dict[str, Any]],
    snapshot_projects: list[dict[str, Any]],
    mr_records: list[dict[str, Any]],
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """
    Формирует сводки по группам с учётом потомков (groups[]).
    Возвращает (groups_list, extra_warnings).
    """
    extra_warnings: list[dict[str, Any]] = []
    group_names: dict[int, str] = {}
    parent_by_group: dict[int, int | None] = {}
    children_by_group: dict[int, list[int]] = {}

    for grp in snapshot_groups:
        gid = grp.get("group_id")
        if type(gid) is int and gid > 0:
            group_names[gid] = grp.get("name") or f"Group {gid}"
            parent_by_group[gid] = grp.get("parent_id")
            children_by_group.setdefault(gid, [])

    for gid, parent_id in parent_by_group.items():
        if parent_id is None:
            continue
        if parent_id not in group_names:
            extra_warnings.append(
                {
                    "code": "unknown_parent_group",
                    "message": f"У группы {gid} указан неизвестный родитель {parent_id}",
                    "project_id": None,
                    "mr_id": None,
                    "path": None,
                }
            )
            continue
        if parent_id == gid:
            raise ValueError(f"Обнаружен цикл в иерархии групп: группа {gid} ссылается сама на себя")
        children_by_group[parent_id].append(gid)

    # Проверяем отсутствие циклов в лесу групп и находим всех потомков для каждой группы
    descendants_map: dict[int, set[int]] = {}
    for root_gid in group_names:
        visited: set[int] = set()
        stack: list[int] = [root_gid]
        while stack:
            curr = stack.pop()
            if curr in visited:
                raise ValueError(f"Обнаружен цикл в иерархии групп с участием группы {curr}")
            visited.add(curr)
            for child in children_by_group.get(curr, []):
                stack.append(child)
        descendants_map[root_gid] = visited

    project_to_group: dict[int, int | None] = {}
    for proj in snapshot_projects:
        pid = proj.get("project_id")
        if type(pid) is int and pid > 0:
            project_to_group[pid] = proj.get("group_id")

    result: list[dict[str, Any]] = []
    for gid in sorted(group_names.keys()):
        allowed_groups = descendants_map[gid]
        bucket = _empty_bucket()
        for mr in mr_records:
            mr_gid = project_to_group.get(mr["project_id"])
            if mr_gid in allowed_groups:
                _accumulate_mr(bucket, mr)

        result.append(
            {
                "group_id": gid,
                "name": group_names[gid],
                "summary": _bucket_to_summary(bucket),
            }
        )

    return result, extra_warnings

def build_releases_breakdown(
    snapshot_releases: list[dict[str, Any]],
    mr_records: list[dict[str, Any]],
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """
    Формирует сводки по релизам внутри выборки (releases[]).
    При неизвестном составе релиза пропускает строку и возвращает предупреждение.
    """
    extra_warnings: list[dict[str, Any]] = []
    mr_by_key: dict[tuple[int, int], dict[str, Any]] = {
        (mr["project_id"], mr["mr_id"]): mr for mr in mr_records
    }

    sorted_releases = sorted(
        snapshot_releases,
        key=lambda r: (r.get("project_id") or 0, r.get("tag") or ""),
    )

    result: list[dict[str, Any]] = []
    for rel in sorted_releases:
        pid = rel.get("project_id")
        tag = rel.get("tag")
        if type(pid) is not int or pid <= 0 or not isinstance(tag, str) or not tag:
            continue

        if rel.get("membership_known") is False:
            extra_warnings.append(
                {
                    "code": "unknown_membership",
                    "message": f"Состав релиза {tag} неизвестен",
                    "project_id": pid,
                    "mr_id": None,
                    "path": None,
                }
            )
            continue

        bucket = _empty_bucket()
        seen_in_release: set[int] = set()
        for rel_mr_id in rel.get("mr_ids") or []:
            if type(rel_mr_id) is not int or rel_mr_id in seen_in_release:
                continue
            seen_in_release.add(rel_mr_id)
            mr_item = mr_by_key.get((pid, rel_mr_id))
            if mr_item is not None:
                _accumulate_mr(bucket, mr_item)

        result.append(
            {
                "project_id": pid,
                "tag": tag,
                "summary": _bucket_to_summary(bucket),
            }
        )

    return result, extra_warnings

def build_timeline_breakdown(
    mr_records: list[dict[str, Any]],
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """
    Агрегирует операции по дате слияния (merged_at) в UTC (timeline[]).
    Не добавляет нулевые дни без MR. При отсутствии merged_at пропускает MR
    в динамике и возвращает предупреждение missing_merged_at.
    """
    extra_warnings: list[dict[str, Any]] = []
    by_day: dict[str, dict[str, int]] = {}

    for mr in mr_records:
        merged_at_raw = mr.get("merged_at")
        if not merged_at_raw:
            extra_warnings.append(
                {
                    "code": "missing_merged_at",
                    "message": "Отсутствует дата слияния merged_at, MR пропущен в динамике",
                    "project_id": mr["project_id"],
                    "mr_id": mr["mr_id"],
                    "path": None,
                }
            )
            continue

        merged_dt = parse_utc_timestamp(merged_at_raw)
        if merged_dt is None:
            continue

        day_str = merged_dt.strftime("%Y-%m-%d")
        day_bucket = by_day.setdefault(day_str, {"ai": 0, "human": 0, "unknown": 0})
        known_changes = mr["known_changes"]
        category = mr["category"]
        if known_changes > 0:
            if category == "ai":
                day_bucket["ai"] += known_changes
            elif category == "human":
                day_bucket["human"] += known_changes
            else:
                day_bucket["unknown"] += known_changes

    result: list[dict[str, Any]] = []
    for day_str in sorted(by_day.keys()):
        b = by_day[day_str]
        ai_pct, _, _ = round_category_shares(b["ai"], b["human"], b["unknown"])
        result.append(
            {
                "date": day_str,
                "ai_changes": b["ai"],
                "human_changes": b["human"],
                "unknown_changes": b["unknown"],
                "ai_percentage": ai_pct,
            }
        )

    return result, extra_warnings
