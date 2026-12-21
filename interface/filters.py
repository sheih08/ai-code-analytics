from datetime import date, datetime, timedelta, timezone
from urllib.parse import urlsplit


CATEGORIES = {"ai": "AI-агенты", "human": "Люди", "unknown": "Неизвестно"}


def author_label(identity: int | None, name: str | None) -> str:
    if identity is None:
        return "Автор неизвестен"
    return f"{name} · ID {identity}" if name else f"ID {identity}"


def number(value: int | float | None) -> str:
    if value is None:
        return "—"
    return f"{value:,.1f}".removesuffix(".0").replace(",", " ").replace(".", ",")


def percent(value: int | float | None) -> str:
    return number(value) + " %" if value is not None else "—"


def utc_text(value: str | None, fmt: str = "%d.%m.%Y %H:%M") -> str:
    if not value:
        return "—"
    return datetime.fromisoformat(value).astimezone(timezone.utc).strftime(fmt)


def make_filters(project_id: int | None = None, group_id: int | None = None,
                 tag: str | None = None, days: tuple[date, ...] | None = None) -> dict:
    if project_id is not None and group_id is not None:
        raise ValueError("Выберите либо проект, либо группу.")
    if tag is not None and (not project_id or not tag or days is not None):
        raise ValueError("Для релиза выберите один проект и уберите период.")
    start = end = None
    if days is not None:
        if len(days) != 2 or days[0] > days[1]:
            raise ValueError("Выберите начало и конец периода в календаре.")
        start = days[0].isoformat() + "T00:00:00Z"
        end = (days[1] + timedelta(days=1)).isoformat() + "T00:00:00Z"
    return {"project_id": project_id, "group_id": group_id, "release_tag": tag,
            "start": start, "end": end}


def scope_name(catalog: dict, filters: dict) -> str:
    for collection, field in (("projects", "project_id"), ("groups", "group_id")):
        if filters[field] is not None:
            for item in catalog[collection]:
                if item[field] == filters[field]:
                    return item["name"]
            return f"ID {filters[field]}"
    return "Все проекты"


def interval_name(filters: dict) -> str:
    if filters["release_tag"]:
        return "Релиз " + filters["release_tag"]
    if filters["start"]:
        until = datetime.fromisoformat(filters["end"]).astimezone(timezone.utc)
        last_day = (until - timedelta(days=1)).strftime("%d.%m.%Y")
        return utc_text(filters["start"], "%d.%m.%Y") + " – " + last_day
    return "Вся история"


def mr_key(row: dict) -> tuple[int, int]:
    return row["project_id"], row["mr_id"]


def select_details(report: dict, category: str | None, author: int | None,
                   path: str) -> tuple[list, list]:
    query = path.strip().casefold()
    files = [f for f in report["files"] if query in f["path"].casefold()]
    matches = {mr_key(f) for f in files}
    records = [
        mr for mr in report["merge_requests"]
        if (not category or mr["category"] == category)
        and (author is None or mr["author_id"] == author)
        and (not query or mr_key(mr) in matches)
    ]
    keys = {mr_key(mr) for mr in records}
    return records, [f for f in files if mr_key(f) in keys]


def valid_url(url: str | None) -> bool:
    if not url or any(c.isspace() for c in url):
        return False
    try:
        parts = urlsplit(url)
        return bool(parts.scheme in ("http", "https") and parts.hostname
                    and not parts.username and parts.port != 0 and "\\" not in url)
    except ValueError:
        return False
