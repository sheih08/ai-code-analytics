"""Преобразование ответов API в сырой объект контракта 2.0."""

from datetime import datetime, timezone
from urllib.parse import urlsplit

import requests

from .transport import AccessDenied, GitLab

FLAGS = ("new_file", "deleted_file", "renamed_file", "generated_file", "collapsed", "too_large")


def _positive_id(value: int) -> bool:
    return type(value) is int and value > 0


def _validate(base_url: str, project_id: int, release_map: dict) -> str:
    base = base_url.rstrip("/")
    parts = urlsplit(base)
    if (parts.scheme not in ("http", "https") or not parts.hostname
            or parts.username is not None or parts.query or parts.fragment
            or parts.path.endswith("/api/v4")):
        raise ValueError("Укажите базовый адрес GitLab без токена и /api/v4.")
    if not _positive_id(project_id):
        raise ValueError("Нужен положительный ID проекта.")
    if not isinstance(release_map, dict):
        raise ValueError("Ожидается карта релизов проекта.")
    for tag, members in release_map.items():
        if (not isinstance(tag, str) or not tag.strip() or not isinstance(members, list)
                or not all(_positive_id(i) for i in members)):
            raise ValueError("Ожидается тег со списком положительных iid.")
    return base


def _groups(api: GitLab, namespace: dict, warn) -> list:
    if namespace.get("kind") != "group":
        return []
    groups = []
    visited = set()
    group = namespace
    while group:
        identity = group.get("id")
        if not _positive_id(identity) or identity in visited:
            raise ValueError("Некорректная иерархия групп.")
        visited.add(identity)
        parent = group.get("parent_id")
        groups.append({"group_id": identity, "name": group["name"], "parent_id": parent})
        if not parent:
            break
        if not _positive_id(parent):
            raise ValueError("Некорректный ID родительской группы.")
        try:
            group, _ = api.get(f"/groups/{parent}")
        except AccessDenied as exc:
            if exc.status == 401:
                raise
            group = None
        except RuntimeError:
            group = None
        if not isinstance(group, dict) or group.get("id") != parent:
            warn("missing_parent", f"Недоступна родительская группа {parent}.")
            groups[-1]["parent_id"] = None
            break
    return groups


def _diffs(api: GitLab, path: str, iid: int, warn) -> tuple[list, bool]:
    files = {}
    complete = True
    try:
        for row in api.rows(f"{path}/{iid}/diffs"):
            file = {key: row.get(key) for key in ("old_path", "new_path", "diff", "binary")}
            file.update({key: bool(row.get(key)) for key in FLAGS})
            name = file["old_path"] if file["deleted_file"] else file["new_path"]
            if not name:
                warn("incomplete_diff", "У файла отсутствует путь.", iid)
                complete = False
                continue
            if name in files:
                if files[name] != file:
                    raise ValueError("Противоречивые версии файла в одном MR.")
                continue
            files[name] = file
            missing = file["diff"] is None or file["collapsed"] or file["too_large"]
            if missing and not (file["binary"] or file["generated_file"]):
                complete = False
                warn("incomplete_diff", "GitLab ограничил или пропустил diff.", iid, name)
    except AccessDenied as exc:
        if exc.status == 401:
            raise
        warn("incomplete_diff", "Нет доступа к изменениям этого MR.", iid)
        complete = False
    except RuntimeError as exc:
        warn("incomplete_diff", f"Неполный список файлов. {exc}", iid)
        complete = False
    return list(files.values()), complete


def _merge_requests(api: GitLab, project_id: int, warn) -> dict:
    path = f"/projects/{project_id}/merge_requests"
    records = {}
    for row in api.rows(path, state="all", scope="all", order_by="created_at", sort="asc"):
        iid = row.get("iid")
        if not _positive_id(iid) or row.get("project_id", project_id) != project_id:
            raise ValueError("Неверный идентификатор MR или проекта.")
        record = {
            "project_id": project_id, "mr_id": iid,
            "author_id": (row.get("author") or {}).get("id"),
            "merge_user_id": (row.get("merge_user") or {}).get("id"),
            "state": row["state"], "target_branch": row["target_branch"],
            "created_at": row.get("created_at"), "merged_at": row.get("merged_at"),
            "web_url": row.get("web_url"),
        }
        if iid in records and records[iid] != record:
            raise ValueError("Противоречивые версии MR.")
        records[iid] = record
    for iid, record in records.items():
        record["files"], record["files_complete"] = _diffs(api, path, iid, warn)
    return records


def _releases(api: GitLab, project_id: int, mapping: dict, records: dict, warn) -> list:
    releases = {}
    for row in api.rows(f"/projects/{project_id}/releases"):
        tag = row["tag_name"]
        members = sorted(set(mapping.get(tag, [])))
        missing = set(members).difference(records)
        known = tag in mapping and not missing
        if not known and tag not in releases:
            warn("unknown_membership", f"Не определён состав релиза {tag}.")
            for iid in sorted(missing):
                warn("missing_member", f"Участник релиза {tag} отсутствует.", iid)
        release = {
            "project_id": project_id, "tag": tag, "released_at": row.get("released_at"),
            "membership_known": known, "mr_ids": members if known else [],
        }
        if tag in releases and releases[tag] != release:
            raise ValueError("Противоречивые сведения о релизе.")
        releases[tag] = release
    for tag in sorted(mapping.keys() - releases.keys()):
        warn("missing_release", f"Релиз {tag} из карты не опубликован.")
    return list(releases.values())


def fetch_raw(base_url: str, project_id: int, *, token=None,
              release_map=None, session=None) -> dict:
    """Загрузить один проект. Сессию вызывающего кода оставляем открытой."""
    mapping = {} if release_map is None else release_map
    base = _validate(base_url, project_id, mapping)
    warnings = []

    def warn(code, message, mr_id=None, path=None):
        warnings.append({"code": code, "message": message, "project_id": project_id,
                         "mr_id": mr_id, "path": path})

    connection = requests.Session() if session is None else session
    api = GitLab(base, token, connection)
    try:
        project, _ = api.get(f"/projects/{project_id}")
        if not isinstance(project, dict) or project.get("id") != project_id:
            raise RuntimeError("GitLab вернул неожиданные сведения о проекте.")
        groups = _groups(api, project.get("namespace") or {}, warn)
        records = _merge_requests(api, project_id, warn)
        releases = _releases(api, project_id, mapping, records, warn)
        return {
            "contract_version": "2.0", "source": base,
            "captured_at": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
            "groups": groups,
            "projects": [{"project_id": project_id, "name": project["name"],
                          "group_id": groups[0]["group_id"] if groups else None}],
            "releases": releases, "merge_requests": list(records.values()),
            "warnings": warnings,
        }
    except (KeyError, TypeError, AttributeError):
        raise RuntimeError("Ответ GitLab не соответствует ожидаемой структуре.") from None
    finally:
        if session is None:
            connection.close()
