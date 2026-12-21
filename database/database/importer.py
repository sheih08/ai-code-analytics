from hashlib import sha256
from .database import connection
from .history import normalize_labels, conflicts
from .normalization import canonical, normalize_snapshot, unique


def save_dataset(db_path: str, snapshot: dict, labels: dict) -> str:
    data = normalize_snapshot(snapshot)
    labels = normalize_labels(labels)
    actors = labels["actors"]
    mrs = data["merge_requests"]
    payload = {k: v for k, v in data.items() if k != "captured_at"}
    dataset_id = sha256(canonical([payload, labels]).encode()).hexdigest()
    users = {a["author_id"] for a in actors}
    users.update(
        m[k] for m in mrs for k in ("author_id", "merge_user_id") if m[k] is not None
    )
    warnings = unique(data["warnings"] + conflicts(mrs, actors))
    with connection(db_path, "rw") as db:
        cursor = db.execute(
            """INSERT INTO datasets
            (dataset_id,source,captured_at,contract_version,labels_version,simulated)
            VALUES (?,?,?,?,?,?) ON CONFLICT(dataset_id) DO NOTHING""",
            (
                dataset_id,
                data["source"],
                data["captured_at"],
                data["contract_version"],
                labels["labels_version"],
                labels["simulated"],
            ),
        )
        if not cursor.rowcount:
            return dataset_id

        def insert(table: str, columns: str, rows) -> None:
            # Table and column names are internal constants. Bind every data value.
            names = columns.split()
            sql = f"INSERT INTO {table} (dataset_id,{','.join(names)}) VALUES (?{',?'*len(names)})"
            db.executemany(
                sql, ((dataset_id, *(row[k] for k in names)) for row in rows)
            )

        insert("groups", "group_id name parent_id", data["groups"])
        insert("projects", "project_id name group_id", data["projects"])
        insert("users", "author_id", ({"author_id": i} for i in sorted(users)))
        insert(
            "user_history",
            "author_id type name role valid_from valid_to source",
            actors,
        )
        insert(
            "merge_requests",
            "project_id mr_id author_id merge_user_id state target_branch created_at merged_at web_url files_complete",
            mrs,
        )
        insert(
            "file_changes",
            "project_id mr_id path additions deletions complete",
            (
                dict(f, project_id=m["project_id"], mr_id=m["mr_id"])
                for m in mrs
                for f in m["files"]
            ),
        )
        insert(
            "releases", "project_id tag released_at membership_known", data["releases"]
        )
        insert(
            "release_mr",
            "project_id tag mr_id",
            (dict(r, mr_id=i) for r in data["releases"] for i in r["mr_ids"]),
        )
        insert("warnings", "code message project_id mr_id path", warnings)
    return dataset_id
