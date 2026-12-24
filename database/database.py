import sqlite3
from contextlib import contextmanager, closing
from pathlib import Path
from typing import Iterator


@contextmanager
def connection(db_path: str, mode: str = "ro") -> Iterator[sqlite3.Connection]:
    try:
        path = Path(db_path).resolve()
        if mode == "rwc":
            path.parent.mkdir(parents=True, exist_ok=True)
        with closing(
            sqlite3.connect(f"{path.as_uri()}?mode={mode}", uri=True, timeout=15)
        ) as db:
            db.row_factory = sqlite3.Row
            db.execute("PRAGMA foreign_keys=ON")
            with db:
                yield db
    except sqlite3.IntegrityError as exc:
        raise ValueError("Нарушение целостности данных") from exc
    except (sqlite3.Error, OSError) as exc:
        raise RuntimeError("База данных SQLite недоступна") from exc


def init_db(db_path: str) -> None:
    with connection(db_path, "rwc") as db:
        db.executescript(
            Path(__file__).with_name("schema.sql").read_text(encoding="utf-8")
        )
