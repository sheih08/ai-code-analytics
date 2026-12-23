from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

VALID_CATEGORIES: frozenset[str] = frozenset({"ai", "human", "unknown"})


def parse_utc_timestamp(value: str | None) -> datetime | None:
    """Разбирает строку ISO 8601 и переводит её в UTC."""
    if value is None or not isinstance(value, str) or not value.strip():
        return None
    normalized = value.strip()
    if normalized.endswith("Z"):
        normalized = normalized[:-1] + "+00:00"
    dt = datetime.fromisoformat(normalized)
    if dt.tzinfo is None:
        raise ValueError(f"Временная метка должна содержать часовой пояс: {value!r}")
    return dt.astimezone(timezone.utc)


def index_labels(labels: dict[str, Any]) -> dict[int, list[dict[str, Any]]]:
    """Индексирует записи меток по положительному целочисленному author_id."""
    indexed: dict[int, list[dict[str, Any]]] = {}
    if not isinstance(labels, dict):
        return indexed

    for entry in labels.get("actors") or []:
        author_id = entry.get("author_id")
        if type(author_id) is not int or author_id <= 0:
            continue
        indexed.setdefault(author_id, []).append(entry)
    return indexed


def resolve_actor(
    author_id: Any,
    created_at: str | None,
    indexed_labels: dict[int, list[dict[str, Any]]],
) -> tuple[str, str | None, str | None, dict[str, Any] | None]:
    """
    Определяет категорию автора по его ID, моменту создания MR и истории меток.
    Интервал действия метки: valid_from <= created_at < valid_to.

    Для явных меток (ai / human) поле source должно быть указано непосредственно
    в записи actors; при его отсутствии выбрасывается ValueError.

    Возвращает кортеж:
    (category, label_source, actor_name, warning_or_none)
    """
    if type(author_id) is not int or author_id <= 0:
        return "unknown", None, None, None

    records = indexed_labels.get(author_id)
    if not records:
        return "unknown", None, None, None

    if created_at is None:
        return "unknown", None, None, None

    created_dt = parse_utc_timestamp(created_at)
    if created_dt is None:
        return "unknown", None, None, None

    matching: list[dict[str, Any]] = []
    for record in records:
        valid_from_dt = parse_utc_timestamp(record.get("valid_from"))
        if valid_from_dt is None:
            continue
        valid_to_raw = record.get("valid_to")
        valid_to_dt = parse_utc_timestamp(valid_to_raw) if valid_to_raw is not None else None

        if valid_from_dt <= created_dt and (valid_to_dt is None or created_dt < valid_to_dt):
            matching.append(record)

    if len(matching) == 0:
        return "unknown", None, None, None

    if len(matching) > 1:
        warning = {
            "code": "ambiguous_label",
            "message": f"Конфликт действующих меток для автора {author_id}",
            "project_id": None,
            "mr_id": None,
            "path": None,
        }
        return "unknown", None, None, warning

    chosen = matching[0]
    raw_type = chosen.get("type")
    category = raw_type if raw_type in VALID_CATEGORIES else "unknown"
    raw_source = chosen.get("source")
    source = raw_source.strip() if isinstance(raw_source, str) and raw_source.strip() else None

    if category != "unknown" and source is None:
        raise ValueError(f"Для явной метки автора {author_id} отсутствует обязательный source")

    label_source = source if category != "unknown" else None
    actor_name = chosen.get("name")
    return category, label_source, actor_name, None
