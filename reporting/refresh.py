"""Import GitLab data or an already measured snapshot into SQLite."""

import argparse
import json
import os
import sys
from datetime import datetime
from pathlib import Path
from typing import NamedTuple
from urllib.parse import urlsplit


class _ImportResult(NamedTuple):
    dataset_id: str
    projects: int
    merge_requests: int
    files: int


def _positive_id(value: object) -> bool:
    return type(value) is int and value > 0


def _text(value: object) -> bool:
    return isinstance(value, str) and bool(value.strip())


def _timestamp(value: str) -> datetime:
    if not _text(value):
        raise ValueError("Expected an ISO 8601 timestamp")
    parsed = datetime.fromisoformat(value)
    if parsed.tzinfo is None:
        raise ValueError("Timezone required")
    return parsed


def _validate_inputs(db_path: str, labels: dict) -> None:
    if not _text(db_path) or Path(db_path).is_dir():
        raise ValueError("Expected a database file path")
    if not (isinstance(labels, dict) and _text(labels.get("labels_version"))
            and isinstance(labels.get("simulated"), bool)
            and isinstance(labels.get("actors"), list)):
        raise ValueError("Invalid labels header")
    for actor in labels["actors"]:
        if not (isinstance(actor, dict) and _positive_id(actor.get("author_id"))
                and actor.get("type") in ("ai", "human", "unknown")
                and all(_text(actor.get(k)) for k in ("name", "role", "source"))
                and "valid_to" in actor):
            raise ValueError("Invalid actor")
        start = _timestamp(actor.get("valid_from"))
        if actor["valid_to"] is not None and _timestamp(actor["valid_to"]) <= start:
            raise ValueError("Invalid actor validity period")


def _validate_source(base_url: str, project_id: int, release_map: dict) -> None:
    if not _positive_id(project_id) or not _text(base_url):
        raise ValueError("Expected a GitLab URL and positive project ID")
    url = urlsplit(base_url)
    if (url.scheme not in ("https", "http") or not url.hostname or url.port == 0
            or url.username is not None or url.query or url.fragment
            or any(c.isspace() for c in base_url) or "\\" in base_url
            or url.path.rstrip("/").endswith(("/api", "/api/v4"))):
        raise ValueError("Expected a GitLab base URL without credentials or API path")
    if not isinstance(release_map, dict):
        raise ValueError("Expected a release map")
    for tag, ids in release_map.items():
        if not _text(tag) or not isinstance(ids, list) or not all(map(_positive_id, ids)):
            raise ValueError("Expected a tag and a list of positive MR IDs")


def _save(db_path: str, measured: dict, labels: dict) -> _ImportResult:
    # Offline imports require only the storage package.
    from database import init_db, normalize_snapshot, save_dataset

    snapshot = normalize_snapshot(measured)
    mrs = snapshot["merge_requests"]
    counts = len(snapshot["projects"]), len(mrs), sum(len(mr["files"]) for mr in mrs)
    Path(db_path).parent.mkdir(parents=True, exist_ok=True)
    init_db(db_path)
    dataset_id = save_dataset(db_path, snapshot, labels)
    if not _text(dataset_id):
        raise RuntimeError("Storage returned no dataset ID")
    return _ImportResult(dataset_id, *counts)


def _online(db_path: str, base_url: str, project_id: int, *, labels: dict,
            release_map: dict, token=None, session=None) -> _ImportResult:
    _validate_inputs(db_path, labels)
    _validate_source(base_url, project_id, release_map)
    from analytics import measure_snapshot
    from gitlab_integration.client import fetch_raw

    raw = fetch_raw(base_url, project_id, token=token, release_map=release_map, session=session)
    return _save(db_path, measure_snapshot(raw), labels)


def refresh_dataset(db_path: str, base_url: str, project_id: int, *,
                    labels: dict, release_map: dict, token=None, session=None) -> str:
    """Run the contract 2.0 pipeline and return the ID assigned by storage."""
    return _online(db_path, base_url, project_id, labels=labels, release_map=release_map,
                   token=token, session=session).dataset_id


def _read_json(path: Path) -> dict:
    with path.open(encoding="utf-8-sig") as file:
        data = json.load(file)
    if not isinstance(data, dict):
        raise ValueError("Expected a JSON object")
    return data


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--db", required=True, help="SQLite database file")
    parser.add_argument("--labels", required=True, type=Path, help="Actor labels JSON")
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--measured", type=Path, help="Offline measured JSON")
    source.add_argument("--base-url", help="GitLab base URL (uses GITLAB_TOKEN)")
    parser.add_argument("--project-id", type=int)
    parser.add_argument("--release-map", type=Path)
    args = parser.parse_args(argv)
    if args.measured and (args.project_id is not None or args.release_map):
        parser.error("--measured cannot be combined with GitLab options")
    if not args.measured and (args.project_id is None or not args.release_map):
        parser.error("--base-url requires --project-id and --release-map")

    stage = "чтение файла меток"
    try:
        labels = _read_json(args.labels)
        if args.measured:
            stage = "проверка пути БД и меток"
            _validate_inputs(args.db, labels)
            stage = "чтение файла измерений"
            measured = _read_json(args.measured)
            stage = "нормализация и сохранение измерений"
            result = _save(args.db, measured, labels)
        else:
            token = os.environ.get("GITLAB_TOKEN", "").strip()
            if not token:
                parser.error("Set GITLAB_TOKEN for GitLab imports")
            stage = "чтение карты релизов"
            releases = _read_json(args.release_map)
            stage = "проверка настроек, загрузка из GitLab и импорт"
            result = _online(args.db, args.base_url, args.project_id, labels=labels,
                             release_map=releases, token=token)
    except json.JSONDecodeError as exc:
        print(f"Ошибка JSON ({stage}), строка {exc.lineno}, столбец {exc.colno}.",
              file=sys.stderr)
        return 1
    except ImportError as exc:
        print(f"Не удалось подключить модуль {exc.name}. Проверьте установку и состав проекта.",
              file=sys.stderr)
        return 1
    except Exception as exc:
        # A GitLab client exception may include request details or secrets.
        print(f"Ошибка импорта ({stage}, {type(exc).__name__}).", file=sys.stderr)
        return 1
    print(f"dataset_id={result.dataset_id} projects={result.projects} "
          f"merge_requests={result.merge_requests} files={result.files}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
