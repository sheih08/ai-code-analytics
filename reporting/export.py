"""Serialize the report already displayed by Streamlit or requested over HTTP."""

import csv
import json
from collections import defaultdict
from io import StringIO

META_FIELDS = ("dataset_id", "contract_version", "labels_version", "metric_version", "status")
MR_FIELDS = ("project_id", "mr_id", "author_id", "category", "label_source", "merged_at")
FILE_FIELDS = ("path", "additions", "deletions", "complete")
COLUMNS = (*META_FIELDS, *MR_FIELDS, "release_tags", *FILE_FIELDS, "web_url", "mr_complete", "filters")


def _json(value: object) -> str:
    return json.dumps(value, ensure_ascii=False, allow_nan=False, separators=(",", ":"))


def export_json(report: dict) -> bytes:
    return _json(report).encode("utf-8")


def _safe(value: object) -> object:
    if isinstance(value, str) and (
        value.startswith(("\t", "\r", "\n"))
        or value.lstrip().startswith(("=", "+", "-", "@", "＝", "＋", "－", "＠"))
    ):
        return "'" + value
    return value


def export_csv(report: dict) -> bytes:
    files = defaultdict(list)
    for file in report["files"]:
        files[file["project_id"], file["mr_id"]].append(file)

    output = StringIO(newline="")
    writer = csv.DictWriter(output, fieldnames=COLUMNS)
    writer.writeheader()
    meta = report["meta"]
    common = {key: meta[key] for key in META_FIELDS}
    common["filters"] = _json(meta["filters"])
    for mr in report["merge_requests"]:
        row = {**common, **{key: mr[key] for key in MR_FIELDS}}
        row.update(web_url=mr["web_url"], mr_complete=mr["complete"],
                   release_tags=_json(sorted(mr["release_tags"])))
        matches = files.pop((mr["project_id"], mr["mr_id"]), [])
        # Keep a row for an MR whose diff is empty or unavailable.
        for file in matches or [{"complete": mr["complete"]}]:
            record = {**row, **{key: file.get(key) for key in FILE_FIELDS}}
            writer.writerow({key: _safe(value) for key, value in record.items()})
    if files:
        raise ValueError("File without matching merge request")
    return output.getvalue().encode("utf-8-sig")
