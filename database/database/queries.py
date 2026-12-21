"""Read a single immutable dataset. Keep files, tags and labels independent."""

import sqlite3
from .database import connection
from .normalization import (
    check_tree,
    fields,
    instant,
    number,
    text,
    unique,
    utc,
    warning,
)


def rows(db: sqlite3.Connection, sql: str, *args) -> list:
    return [dict(r) for r in db.execute(sql, args)]


def metadata(db: sqlite3.Connection, dataset_id: str) -> dict:
    record = db.execute(
        "SELECT * FROM datasets WHERE dataset_id=?", (text(dataset_id),)
    ).fetchone()
    if record is None:
        raise LookupError("Снимок не найден")
    return dict(record)


def get_catalog(db_path: str, dataset_id: str) -> dict:
    with connection(db_path) as db:
        meta = metadata(db, dataset_id)
        groups = rows(
            db,
            "SELECT group_id,name,parent_id FROM groups WHERE dataset_id=? ORDER BY group_id",
            dataset_id,
        )
        projects = rows(
            db,
            "SELECT project_id,name,group_id FROM projects WHERE dataset_id=? ORDER BY project_id",
            dataset_id,
        )
        releases = rows(
            db,
            "SELECT project_id,tag,released_at,membership_known FROM releases WHERE dataset_id=? ORDER BY project_id,tag",
            dataset_id,
        )
        for r in releases:
            r["membership_known"] = bool(r["membership_known"])
        return dict(
            dataset_id=dataset_id,
            captured_at=meta["captured_at"],
            simulated=bool(meta["simulated"]),
            groups=groups,
            projects=projects,
            releases=releases,
        )


def validate(filters: dict) -> dict:
    fields(filters, "project_id group_id release_tag start end")
    f = filters.copy()
    for key in ("project_id", "group_id"):
        if f[key] is not None:
            number(f[key])
    if f["project_id"] and f["group_id"]:
        raise ValueError("Выберите проект или группу")
    if f["release_tag"] is not None:
        text(f["release_tag"])
        if not f["project_id"] or f["start"] is not None or f["end"] is not None:
            raise ValueError("Релиз требует проекта без периода")
    if f["start"] is not None or f["end"] is not None:
        if instant(f["start"]) >= instant(f["end"]):
            raise ValueError("Начало периода должно быть раньше конца")
        for key in ("start", "end"):
            f[key] = utc(f[key])
    return f


def scope(catalog: dict, f: dict) -> tuple[list, list, list]:
    projects = catalog["projects"]
    groups = catalog["groups"]
    parents = {g["group_id"]: g["parent_id"] for g in groups}
    check_tree(parents)
    if f["project_id"]:
        projects = [p for p in projects if p["project_id"] == f["project_id"]]
        if not projects:
            raise LookupError("Проект не найден")
        selected = set()
        node = projects[0]["group_id"]
        while node is not None:
            selected.add(node)
            node = parents.get(node)
        groups = [g for g in groups if g["group_id"] in selected]
    if f["group_id"]:
        root = f["group_id"]
        if root not in parents:
            raise LookupError("Группа не найдена")
        children = {}
        for child, parent in parents.items():
            children.setdefault(parent, []).append(child)
        selected = set()
        stack = [root]
        while stack:
            node = stack.pop()
            selected.add(node)
            stack.extend(children.get(node, []))
        groups = [
            dict(g, parent_id=None) if g["group_id"] == root else g
            for g in groups
            if g["group_id"] in selected
        ]
        projects = [p for p in projects if p["group_id"] in selected]
    ids = {p["project_id"] for p in projects}
    tag = f["release_tag"]
    releases = [
        r
        for r in catalog["releases"]
        if r["project_id"] in ids and (tag is None or tag == r["tag"])
    ]
    if tag and not releases:
        raise LookupError("Релиз не найден в проекте")
    return groups, projects, releases


def select_project(
    db: sqlite3.Connection, dataset_id: str, pid: int, f: dict, warnings: list
) -> list:
    sql = """SELECT project_id,mr_id,author_id,merge_user_id,state,target_branch,
             created_at,merged_at,web_url,files_complete FROM merge_requests AS m
             WHERE dataset_id=? AND project_id=? AND state='merged' AND target_branch='main'"""
    params = [dataset_id, pid]
    if f["release_tag"]:
        sql += """ AND EXISTS (SELECT 1 FROM release_mr r WHERE r.dataset_id=m.dataset_id
            AND r.project_id=m.project_id AND r.mr_id=m.mr_id AND r.tag=?)"""
        params.append(f["release_tag"])
    period = (instant(f["start"]), instant(f["end"])) if f["start"] else None
    result = []
    for m in rows(db, sql + " ORDER BY mr_id", *params):
        mid = m["mr_id"]
        if m["merged_at"] is None:
            warnings.append(
                warning("missing_merged_at", "Дата слияния неизвестна", pid, mid)
            )
            if period:
                continue
        elif period and not period[0] <= instant(m["merged_at"]) < period[1]:
            continue
        m["files_complete"] = bool(m["files_complete"])
        m["files"] = rows(
            db,
            """SELECT path,additions,deletions,complete FROM file_changes
            WHERE dataset_id=? AND project_id=? AND mr_id=? ORDER BY path""",
            dataset_id,
            pid,
            mid,
        )
        for file in m["files"]:
            file["complete"] = bool(file["complete"])
        result.append(m)
    return result


def load_selection(db_path: str, dataset_id: str, filters: dict) -> dict:
    f = validate(filters)
    catalog = get_catalog(db_path, dataset_id)
    groups, projects, releases = scope(catalog, f)
    warnings = []
    mrs = []
    actors = []
    tag = f["release_tag"]
    with connection(db_path) as db:
        meta = metadata(db, dataset_id)
        ids = {p["project_id"] for p in projects}
        for pid in sorted(ids):
            mrs.extend(select_project(db, dataset_id, pid, f, warnings))
        keys = {(m["project_id"], m["mr_id"]) for m in mrs}
        related = []
        for r in releases:
            pid = r["project_id"]
            if not r["membership_known"]:
                warnings.append(
                    warning(
                        "unknown_membership",
                        f"Неизвестен состав релиза {r['tag']}",
                        pid,
                    )
                )
            members = db.execute(
                """SELECT mr_id FROM release_mr WHERE dataset_id=?
                AND project_id=? AND tag=? ORDER BY mr_id""",
                (dataset_id, pid, r["tag"]),
            )
            r["mr_ids"] = [i for (i,) in members if (pid, i) in keys]
            if tag or r["mr_ids"] or not f["start"]:
                related.append(r)
        for w in rows(
            db,
            "SELECT code,message,project_id,mr_id,path FROM warnings WHERE dataset_id=?",
            dataset_id,
        ):
            pid, mid = w["project_id"], w["mr_id"]
            if pid is not None and pid not in ids:
                continue
            if w["code"] == "missing_release_mr":
                if tag and not w["message"].startswith(f"Релиз {tag}:"):
                    continue
            elif mid is not None and (pid, mid) not in keys:
                continue
            warnings.append(w)
        for author in sorted(
            {m["author_id"] for m in mrs if m["author_id"] is not None}
        ):
            actors.extend(
                rows(
                    db,
                    """SELECT author_id,type,name,role,valid_from,valid_to,source
                FROM user_history WHERE dataset_id=? AND author_id=? ORDER BY rowid""",
                    dataset_id,
                    author,
                )
            )
    snapshot = dict(
        contract_version=meta["contract_version"],
        captured_at=meta["captured_at"],
        source=meta["source"],
        groups=groups,
        projects=projects,
        releases=related,
        merge_requests=mrs,
        warnings=unique(warnings),
    )
    labels = dict(
        labels_version=meta["labels_version"],
        simulated=catalog["simulated"],
        actors=actors,
    )
    return dict(dataset_id=dataset_id, filters=f, snapshot=snapshot, labels=labels)
