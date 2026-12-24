"""Ограниченные повторы и постраничное чтение GitLab REST API."""

from collections.abc import Iterator
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from time import sleep
from urllib.parse import parse_qs, urljoin, urlsplit

import requests

PAGE_SIZE = 100
ATTEMPTS = 3


class AccessDenied(RuntimeError):
    """Отказ в доступе нельзя выдавать за пустой проект."""

    def __init__(self, status: int):
        self.status = status
        super().__init__(f"GitLab {status}. Проверьте токен и доступ к проекту.")


def retry_delay(value: str | None, attempt: int) -> float:
    if value:
        try:
            seconds = int(value)
        except ValueError:
            try:
                stamp = parsedate_to_datetime(value)
                seconds = (stamp - datetime.now(timezone.utc)).total_seconds()
            except (TypeError, ValueError, OverflowError):
                seconds = 0
        if seconds > 30:
            raise RuntimeError("GitLab ограничил частоту запросов. Повторите позже.")
        if seconds > 0:
            return seconds
    return 0.5 * 2**attempt


class GitLab:
    def __init__(self, base: str, token: str | None, session: requests.Session):
        if token and urlsplit(base).scheme != "https":
            raise ValueError("Для подключения к GitLab с токеном требуется HTTPS.")
        self.api = base + "/api/v4"
        self.session = session
        self.headers = {"PRIVATE-TOKEN": token} if token else {}

    def get(self, path: str, **params) -> tuple:
        for attempt in range(ATTEMPTS):
            delay = None
            try:
                response = self.session.get(
                    self.api + path, params=params, headers=self.headers,
                    timeout=(5, 25), allow_redirects=False,
                )
            except (requests.Timeout, requests.ConnectionError):
                error = "GitLab недоступен. Проверьте соединение."
            except requests.RequestException:
                raise RuntimeError("Не удалось выполнить запрос к GitLab.") from None
            else:
                status = response.status_code
                if status == 200:
                    try:
                        return response.json(), response.headers
                    except ValueError:
                        raise RuntimeError("GitLab вернул некорректный JSON.") from None
                if status in (401, 403):
                    raise AccessDenied(status)
                if status == 404:
                    raise RuntimeError("GitLab 404. Объект не найден или недоступен.")
                error = f"Ошибка ответа GitLab (HTTP {status})."
                if status != 429 and not 500 <= status < 600:
                    raise RuntimeError(error)
                delay = response.headers.get("Retry-After")
            if attempt + 1 < ATTEMPTS:
                sleep(retry_delay(delay, attempt))
        raise RuntimeError(error)

    def rows(self, path: str, **params) -> Iterator[dict]:
        page = 1
        seen = set()
        while True:
            rows, headers = self.get(path, page=page, per_page=PAGE_SIZE, **params)
            if not isinstance(rows, list) or not all(isinstance(r, dict) for r in rows):
                raise RuntimeError("GitLab вернул неверный формат списка.")
            if not rows:
                break
            # Не держим копии всех исходных diff для проверки повторов.
            signature = tuple((r.get("iid"), r.get("tag_name"), r.get("old_path"),
                               r.get("new_path")) for r in rows)
            if signature in seen:
                raise RuntimeError("GitLab повторно вернул ту же страницу.")
            seen.add(signature)
            yield from rows
            next_page = self.next_page(path, headers)
            if not next_page:
                if len(rows) < PAGE_SIZE:
                    break
                next_page = page + 1
            if next_page <= page:
                raise RuntimeError("Обнаружен цикл страниц GitLab.")
            page = next_page

    def next_page(self, path: str, headers: dict) -> int | None:
        # Из Link берём только номер. Адрес и параметры запроса задаёт клиент.
        number = headers.get("X-Next-Page")
        if not number and headers.get("Link"):
            for link in requests.utils.parse_header_links(headers["Link"]):
                if link.get("rel") != "next":
                    continue
                target = urlsplit(urljoin(self.api + path, link["url"]))
                original = urlsplit(self.api + path)
                if (target.scheme, target.netloc) != (original.scheme, original.netloc):
                    raise RuntimeError("Внешняя ссылка пагинации GitLab отклонена.")
                number = parse_qs(target.query).get("page", [None])[0]
                if not number:
                    raise RuntimeError("В ссылке GitLab отсутствует номер страницы.")
        if not number:
            return None
        try:
            return int(number)
        except ValueError:
            raise RuntimeError("Неверный номер страницы GitLab.") from None
