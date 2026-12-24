"""Validate measured GitLab data and produce a deterministic snapshot."""

import json
from datetime import datetime, timezone
from urllib.parse import urlsplit


def canonical(value: object) -> str:
    return json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(",", ":"))


def fields(row: dict, names: str) -> None:
    if not isinstance(row, dict) or set(row) != set(names.split()):
        raise ValueError(f"Ожидаются поля: {names}")


def array(value: list) -> list:
    if not isinstance(value, list):
        raise ValueError("Ожидается список")
    return value


def number(value: int, minimum: int = 1) -> int:
    if type(value) is not int or not minimum <= value < 2**63:
        raise ValueError(f"Ожидается целое число от {minimum} в диапазоне SQLite")
    return value


def text(value: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValueError("Ожидается непустая строка")
    return value


def flag(value: bool) -> bool:
    if type(value) is not bool:
        raise ValueError("Ожидается логический флаг")
    return value


def instant(value: str) -> datetime:
    try:
        date = datetime.fromisoformat(text(value))
        if date.tzinfo is None:
            raise ValueError
        return date.astimezone(timezone.utc)
    except (ValueError, OverflowError) as exc:
        raise ValueError("Нужна дата ISO 8601 с часовым поясом") from exc


def utc(value: str) -> str:
    return instant(value).isoformat().replace("+00:00", "Z")


def unique(rows: list, *keys: str) -> list:
    result = {}
    for row in rows:
        key = tuple(row[k] for k in keys) if keys else canonical(row)
        if key in result and result[key] != row:
            raise ValueError(f"Конфликт записей по ключу {keys}: {key}")
        result[key] = row
    return [result[key] for key in sorted(result)]


def warning(code: str, message: str, project_id=None, mr_id=None, path=None) -> dict:
    return dict(
        code=code, message=message, project_id=project_id, mr_id=mr_id, path=path
    )


def check_tree(parents: dict) -> None:
    done = set()
    for node in parents:
        seen = set()
        while node is not None and node not in done:
            if node in seen:
                raise ValueError("Цикл в иерархии групп")
            seen.add(node)
            node = parents.get(node)
        done.update(seen)


def normalize_mr(item: dict, warnings: list) -> dict:
    fields(
        item,
        "project_id mr_id author_id merge_user_id state target_branch created_at merged_at web_url files_complete files",
    )
    row = item.copy()
    pid = number(row["project_id"])
    mid = number(row["mr_id"])
    for key in ("author_id", "merge_user_id"):
        if row[key] is not None:
            number(row[key])
    for key in ("created_at", "merged_at"):
        if row[key] is not None:
            row[key] = utc(row[key])
    text(row["state"])
    text(row["target_branch"])
    if row["web_url"] is not None:
        text(row["web_url"])
    flag(row["files_complete"])
    files = []
    for file in array(row["files"]):
        if isinstance(file, dict) and "diff" in file:
            raise ValueError("Сырой diff: сначала вызовите measure_snapshot")
        fields(file, "path additions deletions complete")
        path = text(file["path"])
        if flag(file["complete"]):
            number(file["additions"], 0)
            number(file["deletions"], 0)
        else:
            if file["additions"] is not None or file["deletions"] is not None:
                raise ValueError("У неполного файла оба счётчика должны быть null")
            row["files_complete"] = False
            if not any(
                (w["code"], w["project_id"], w["mr_id"], w["path"])
                == ("incomplete_diff", pid, mid, path)
                for w in warnings
            ):
                warnings.append(
                    warning(
                        "incomplete_diff", "Недоступна часть изменений", pid, mid, path
                    )
                )
        files.append(file.copy())
    row["files"] = unique(files, "path")
    return row


def normalize_snapshot(measured: dict) -> dict:
    fields(
        measured,
        "contract_version captured_at source groups projects releases merge_requests warnings",
    )
    if measured["contract_version"] != "2.0":
        raise ValueError("Требуется контракт 2.0")
    source = urlsplit(text(measured["source"]))
    if (
        source.scheme not in ("https", "http")
        or not source.hostname
        or source.username is not None
        or source.query
        or source.fragment
        or "/api/" in source.path
    ):
        raise ValueError("Требуется базовый URL GitLab без токена и пути API")
    result = dict(measured, captured_at=utc(measured["captured_at"]))
    warnings = []
    for w in array(measured["warnings"]):
        if not isinstance(w, dict) or not {"message", "code"} <= w.keys():
            raise ValueError("Неверное предупреждение")
        w = {"project_id": None, "mr_id": None, "path": None, **w}
        fields(w, "code message project_id mr_id path")
        text(w["code"])
        text(w["message"])
        for key in ("project_id", "mr_id"):
            if w[key] is not None:
                number(w[key])
        if w["path"] is not None:
            text(w["path"])
        warnings.append(w)

    for table, key, ref in (
        ("groups", "group_id", "parent_id"),
        ("projects", "project_id", "group_id"),
    ):
        rows = []
        for obj in array(measured[table]):
            fields(obj, f"{key} name {ref}")
            number(obj[key])
            text(obj["name"])
            if obj[ref] is not None:
                number(obj[ref])
            rows.append(obj.copy())
        result[table] = unique(rows, key)
    parents = {g["group_id"]: g["parent_id"] for g in result["groups"]}
    check_tree(parents)
    for group in result["groups"]:
        parent = group["parent_id"]
        if parent is not None and parent not in parents:
            warnings.append(
                warning(
                    "missing_parent",
                    f"Группа {group['group_id']}: нет родителя {parent}",
                )
            )
            group["parent_id"] = None
    projects = {p["project_id"] for p in result["projects"]}
    for p in result["projects"]:
        if p["group_id"] is not None and p["group_id"] not in parents:
            raise ValueError("Группа проекта отсутствует")
    mrs = unique(
        [normalize_mr(m, warnings) for m in array(measured["merge_requests"])],
        "project_id",
        "mr_id",
    )
    keys = {(m["project_id"], m["mr_id"]) for m in mrs}
    if any(pid not in projects for pid, _ in keys):
        raise ValueError("Проект MR отсутствует")
    releases = []
    for obj in array(measured["releases"]):
        fields(obj, "project_id tag released_at membership_known mr_ids")
        pid = number(obj["project_id"])
        if pid not in projects:
            raise ValueError("Проект релиза отсутствует")
        text(obj["tag"])
        ids = sorted({number(i) for i in array(obj["mr_ids"])})
        if not flag(obj["membership_known"]) and ids:
            raise ValueError("Неизвестный состав требует пустого списка MR")
        release = dict(obj, mr_ids=ids)
        if obj["released_at"] is not None:
            release["released_at"] = utc(obj["released_at"])
        releases.append(release)
    result["releases"] = unique(releases, "project_id", "tag")
    for rel in result["releases"]:
        pid = rel["project_id"]
        for mid in rel["mr_ids"]:
            if (pid, mid) not in keys:
                rel["membership_known"] = False
                warnings.append(
                    warning(
                        "missing_release_mr",
                        f"Релиз {rel['tag']}: отсутствует MR !{mid}",
                        pid,
                        mid,
                    )
                )
        if not rel["membership_known"]:
            rel["mr_ids"] = []
    return dict(result, merge_requests=mrs, warnings=unique(warnings))
