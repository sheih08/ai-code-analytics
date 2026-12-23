"""Read saved UC-4 datasets without contacting GitLab."""

from datetime import datetime, timezone
from pathlib import Path

from .export import export_csv

__all__ = ["get_catalog", "get_report", "export_csv"]
FILTER_KEYS = ("project_id", "group_id", "release_tag", "start", "end")


class InvalidFilters(ValueError):
    """Distinguish a bad request from malformed stored data."""


def _utc(value: str) -> datetime:
    try:
        dt = datetime.fromisoformat(value)
        if dt.tzinfo is None:
            raise ValueError
        return dt.astimezone(timezone.utc)
    except (TypeError, ValueError, OverflowError) as exc:
        raise InvalidFilters("Expected ISO 8601 with a time zone") from exc


def normalize_filters(filters: dict) -> dict:
    if not isinstance(filters, dict) or filters.keys() - set(FILTER_KEYS):
        raise InvalidFilters("Unknown filter")
    f = {key: filters.get(key) for key in FILTER_KEYS}
    for key in ("project_id", "group_id"):
        value = f[key]
        if value is not None and (type(value) is not int or not 0 < value < 2**63):
            raise InvalidFilters("Invalid identifier")
    if f["project_id"] and f["group_id"]:
        raise InvalidFilters("Choose either project or group")
    period = f["start"] is not None or f["end"] is not None
    tag = f["release_tag"]
    if tag is not None:
        if not isinstance(tag, str) or not tag.strip() or not f["project_id"] or period:
            raise InvalidFilters("A release requires one project and no dates")
    if period:
        start, end = _utc(f["start"]), _utc(f["end"])
        if start >= end:
            raise InvalidFilters("Expected start < end")
        f["start"] = start.isoformat().replace("+00:00", "Z")
        f["end"] = end.isoformat().replace("+00:00", "Z")
    return f


def _check_storage(db_path: str, dataset_id: str) -> None:
    if not db_path or not dataset_id or not dataset_id.strip() or not Path(db_path).is_file():
        raise RuntimeError("Storage or dataset is not configured")


def get_catalog(db_path: str, dataset_id: str) -> dict:
    _check_storage(db_path, dataset_id)
    import database

    return database.get_catalog(db_path, dataset_id)


def get_report(db_path: str, dataset_id: str, filters: dict) -> dict:
    """Select once, then let analytics build every section from that selection."""
    normalized = normalize_filters(filters)
    _check_storage(db_path, dataset_id)
    import analytics
    import database

    selection = database.load_selection(db_path, dataset_id, normalized)
    return analytics.build_report(selection)
