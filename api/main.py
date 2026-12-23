"""FastAPI entry point. Configuration is read at request time."""

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from reporting.service import InvalidFilters
from .routes import router

app = FastAPI(title="UC-4 · Анализ вклада AI", version="2.0",
              description="Чтение сохранённых снимков. Обновление запускается отдельно.")
app.include_router(router)


def _error(status: int, detail: str) -> JSONResponse:
    return JSONResponse(status_code=status, content={"detail": detail})


@app.exception_handler(RequestValidationError)
@app.exception_handler(InvalidFilters)
async def invalid_request(request: Request, exc: Exception):
    return _error(422, "Проверьте параметры, область выборки и период.")


@app.middleware("http")
async def safe_errors(request: Request, call_next):
    # Never echo exception text, local paths, query values or credentials.
    try:
        return await call_next(request)
    except (KeyError, IndexError):
        # Both also inherit LookupError, but indicate a malformed internal object.
        return _error(500, "Ошибка структуры данных.")
    except LookupError:
        return _error(404, "Снимок или выбранный объект не найден.")
    except (RuntimeError, OSError, ModuleNotFoundError):
        return _error(503, "Хранилище или настройки сервиса недоступны.")
    except Exception:
        return _error(500, "Не удалось сформировать ответ.")
