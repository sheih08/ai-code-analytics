from __future__ import annotations

from copy import deepcopy
from pathlib import PurePosixPath
import re
from typing import Any

HUNK_HEADER_RE = re.compile(r"^@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@")

ALLOWED_EXTENSIONS: frozenset[str] = frozenset({".py"})
EXCLUDED_DIR_NAMES: frozenset[str] = frozenset({"vendor", ".venv", "node_modules"})


class DiffParseError(ValueError):
    """Ошибка разбора или проверки согласованности unified diff."""


def is_file_included(file_entry: dict[str, Any], path: str) -> tuple[bool, str | None]:
    """
    Настраиваемая политика учитываемых файлов.
    Возвращает (включён_ли_файл, причина_исключения).
    """
    if file_entry.get("binary") is True:
        return False, "binary_file"

    if file_entry.get("generated_file") is True:
        return False, "generated_file"

    posix_path = PurePosixPath(path)
    if any(part in EXCLUDED_DIR_NAMES for part in posix_path.parts):
        return False, "excluded_directory"

    if posix_path.suffix.lower() not in ALLOWED_EXTENSIONS:
        return False, "unsupported_extension"

    return True, None


def _split_diff_lf(diff: str) -> list[str]:
    """
    Разделяет текст diff строго по переводу строки LF (с нормализацией CRLF),
    не разбивая строки по символам вроде \\f (form feed) или \\v.
    """
    normalized = diff.replace("\r\n", "\n")
    if normalized.endswith("\n"):
        normalized = normalized[:-1]
    return normalized.split("\n")


def count_diff_lines(diff: str) -> tuple[int, int]:
    """
    Разбирает unified diff и возвращает (additions, deletions).
    Проверяет длины старой и новой стороны каждого блока @@ с учётом контекста
    и сокращённой записи длины 1. При расхождении счётчиков или отсутствии
    корректных блоков выбрасывает DiffParseError.
    """
    if not isinstance(diff, str) or not diff.strip():
        raise DiffParseError("Пустой или некорректный текст diff")

    lines = _split_diff_lf(diff)
    additions = 0
    deletions = 0
    hunks_found = 0

    in_hunk = False
    expected_old = 0
    expected_new = 0
    actual_old = 0
    actual_new = 0

    for line in lines:
        if line.startswith("@@"):
            if in_hunk and (actual_old != expected_old or actual_new != expected_new):
                raise DiffParseError(
                    f"Несоответствие длин блока: ожидалось -{expected_old}/+{expected_new}, "
                    f"получено -{actual_old}/+{actual_new}"
                )

            match = HUNK_HEADER_RE.match(line)
            if not match:
                raise DiffParseError(f"Некорректный заголовок блока: {line}")

            expected_old = int(match.group(2)) if match.group(2) is not None else 1
            expected_new = int(match.group(4)) if match.group(4) is not None else 1
            actual_old = 0
            actual_new = 0
            in_hunk = True
            hunks_found += 1
            continue

        if not in_hunk:
            # Служебные заголовки (diff --git, ---, +++, index и т.д.) вне блока пропускаются
            continue

        if line.startswith("\\ No newline at end of file"):
            continue

        if line.startswith("+"):
            additions += 1
            actual_new += 1
        elif line.startswith("-"):
            deletions += 1
            actual_old += 1
        elif line.startswith(" "):
            actual_old += 1
            actual_new += 1
        elif line == "":
            # На случай если у пустой контекстной строки обрезан ведущий пробел
            actual_old += 1
            actual_new += 1
        else:
            if actual_old != expected_old or actual_new != expected_new:
                raise DiffParseError(
                    f"Блок прерван до завершения: ожидалось -{expected_old}/+{expected_new}, "
                    f"получено -{actual_old}/+{actual_new}"
                )
            in_hunk = False

    if hunks_found == 0:
        raise DiffParseError("В diff не найдено ни одного блока @@")

    if in_hunk and (actual_old != expected_old or actual_new != expected_new):
        raise DiffParseError(
            f"Несоответствие длин последнего блока: ожидалось -{expected_old}/+{expected_new}, "
            f"получено -{actual_old}/+{actual_new}"
        )

    return additions, deletions


def _resolve_file_path(file_entry: dict[str, Any]) -> str:
    """При удалении берёт old_path, иначе new_path (с запасным переходом на old_path)."""
    is_deleted = bool(file_entry.get("deleted_file"))
    old_path = file_entry.get("old_path")
    new_path = file_entry.get("new_path")

    path = old_path if is_deleted else (new_path or old_path)
    if not isinstance(path, str) or not path:
        raise ValueError("У файла отсутствует корректный путь old_path/new_path")
    return path


def _append_unique_warning(
    warnings: list[dict[str, Any]],
    seen: set[tuple[Any, ...]],
    warning: dict[str, Any],
) -> None:
    key = (
        warning.get("code"),
        warning.get("message"),
        warning.get("project_id"),
        warning.get("mr_id"),
        warning.get("path"),
    )
    if key not in seen:
        seen.add(key)
        warnings.append(warning)


def measure_snapshot(raw: dict[str, Any]) -> dict[str, Any]:
    """
    Преобразует сырой снимок GitLab (raw.json) в измеренный снимок (measured.json).
    Не изменяет входной словарь.
    """
    if not isinstance(raw, dict):
        raise ValueError("Ожидался словарь снимка raw")

    result: dict[str, Any] = {
        "contract_version": raw.get("contract_version", "2.0"),
        "captured_at": raw.get("captured_at"),
        "source": raw.get("source"),
        "groups": deepcopy(raw.get("groups", [])),
        "projects": deepcopy(raw.get("projects", [])),
        "releases": deepcopy(raw.get("releases", [])),
        "merge_requests": [],
        "warnings": [],
    }

    seen_warnings: set[tuple[Any, ...]] = set()
    for w in raw.get("warnings") or []:
        _append_unique_warning(result["warnings"], seen_warnings, deepcopy(w))

    for mr in raw.get("merge_requests") or []:
        project_id = mr.get("project_id")
        mr_id = mr.get("mr_id")
        mr_files_complete = bool(mr.get("files_complete", True))
        measured_files: list[dict[str, Any]] = []

        for file_entry in mr.get("files") or []:
            path = _resolve_file_path(file_entry)
            included, exclude_reason = is_file_included(file_entry, path)

            if not included:
                _append_unique_warning(
                    result["warnings"],
                    seen_warnings,
                    {
                        "code": "excluded_file",
                        "message": f"Файл исключён политикой отбора ({exclude_reason})",
                        "project_id": project_id,
                        "mr_id": mr_id,
                        "path": path,
                    },
                )
                continue

            diff_text = file_entry.get("diff")
            is_collapsed = bool(file_entry.get("collapsed"))
            is_too_large = bool(file_entry.get("too_large"))
            is_renamed = bool(file_entry.get("renamed_file"))
            is_new = bool(file_entry.get("new_file"))
            is_deleted = bool(file_entry.get("deleted_file"))

            # Приоритет признаков неполноты GitLab или отсутствия самого поля diff (None)
            if is_collapsed or is_too_large or diff_text is None:
                mr_files_complete = False
                measured_files.append(
                    {
                        "path": path,
                        "additions": None,
                        "deletions": None,
                        "complete": False,
                    }
                )
                _append_unique_warning(
                    result["warnings"],
                    seen_warnings,
                    {
                        "code": "incomplete_diff",
                        "message": "Недоступна часть изменений",
                        "project_id": project_id,
                        "mr_id": mr_id,
                        "path": path,
                    },
                )
                continue

            # Подтверждённое переименование без изменения содержимого (0/0) — строго при diff == ""
            if is_renamed and not is_new and not is_deleted and diff_text == "":
                measured_files.append(
                    {
                        "path": path,
                        "additions": 0,
                        "deletions": 0,
                        "complete": True,
                    }
                )
                continue

            # Подсчёт строк из diff
            try:
                additions, deletions = count_diff_lines(diff_text)
            except DiffParseError:
                mr_files_complete = False
                measured_files.append(
                    {
                        "path": path,
                        "additions": None,
                        "deletions": None,
                        "complete": False,
                    }
                )
                _append_unique_warning(
                    result["warnings"],
                    seen_warnings,
                    {
                        "code": "incomplete_diff",
                        "message": "Недоступна часть изменений",
                        "project_id": project_id,
                        "mr_id": mr_id,
                        "path": path,
                    },
                )
            else:
                measured_files.append(
                    {
                        "path": path,
                        "additions": additions,
                        "deletions": deletions,
                        "complete": True,
                    }
                )

        mr_copy: dict[str, Any] = {
            "project_id": project_id,
            "mr_id": mr_id,
            "author_id": mr.get("author_id"),
            "state": mr.get("state"),
            "target_branch": mr.get("target_branch"),
            "created_at": mr.get("created_at"),
            "merged_at": mr.get("merged_at"),
            "web_url": mr.get("web_url"),
            "files_complete": mr_files_complete,
            "files": measured_files,
            "merge_user_id": mr.get("merge_user_id"),
        }
        result["merge_requests"].append(mr_copy)

    return result
