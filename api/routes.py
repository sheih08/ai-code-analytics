"""Read a single configured database. Updates are CLI-only."""

import os
from typing import Annotated

from fastapi import APIRouter, Depends, Query, Request, Response

from reporting import service
from reporting.export import export_json
from . import schemas as s


def _unique_parameters(request: Request) -> None:
    params = request.query_params
    if len(params.multi_items()) != len(params):
        raise service.InvalidFilters("Repeated query parameter")


router = APIRouter(
    dependencies=[Depends(_unique_parameters)],
    responses={
        404: {"model": s.Error, "description": "Снимок или объект отсутствует"},
        422: {"model": s.Error, "description": "Недопустимые параметры запроса"},
        503: {"model": s.Error, "description": "Нет настроек или доступа к БД"},
        500: {"model": s.Error, "description": "Внутренняя ошибка"},
    },
)


def _source(query: s.SnapshotQuery) -> tuple[str, str]:
    path = os.getenv("UC4_DB_PATH", "")
    version = query.dataset_id or os.getenv("UC4_DATASET_ID", "")
    if not path.strip() or not version.strip():
        raise RuntimeError("Missing server configuration")
    return path, version


def _read(query: s.ReportQuery) -> dict:
    filters = query.model_dump(include=set(service.FILTER_KEYS))
    return service.get_report(*_source(query), filters)


def _report(query: Annotated[s.ReportQuery, Query()]) -> dict:
    return _read(query)


Selected = Annotated[dict, Depends(_report)]


@router.get("/projects", response_model=s.Projects, summary="Проекты и группы снимка")
def projects(query: Annotated[s.SnapshotQuery, Query()]):
    return service.get_catalog(*_source(query))


@router.get("/releases", response_model=s.Releases, summary="Релизы и доступность их состава")
def releases(query: Annotated[s.ReleaseQuery, Query()]):
    catalog = service.get_catalog(*_source(query))
    items = catalog["releases"]
    if query.project_id is not None:
        if not any(p["project_id"] == query.project_id for p in catalog["projects"]):
            raise LookupError("Unknown project")
        items = [r for r in items if r["project_id"] == query.project_id]
    return {"dataset_id": catalog["dataset_id"], "releases": items}


@router.get("/agents", response_model=s.AgentsSection, summary="Агенты за всю историю снимка")
def agents(query: Annotated[s.SnapshotQuery, Query()]):
    return service.get_report(*_source(query), {})


@router.get("/analytics/report", response_model=s.Report, summary="Полный отчёт")
def full_report(report: Selected):
    return report


@router.get("/analytics/summary", response_model=s.SummarySection, summary="Объём и доли изменений")
def summary(report: Selected):
    return report


@router.get("/analytics/agents", response_model=s.AgentsSection, summary="Агенты в выборке")
def selected_agents(report: Selected):
    return report


@router.get("/analytics/projects", response_model=s.ProjectsSection, summary="Сводки по проектам и группам")
def project_totals(report: Selected):
    return report


@router.get("/analytics/details", response_model=s.DetailsSection, summary="Запросы на слияние и файлы")
def details(report: Selected):
    return report


@router.get("/reports/export", response_class=Response, summary="Скачать отчёт",
            responses={200: {"content": {
                "text/csv": {"schema": {"type": "string", "format": "binary"}},
                "application/json": {"schema": {"$ref": "#/components/schemas/Report"}},
            }}})
def export(query: Annotated[s.ExportQuery, Query()]):
    report = _read(query)
    if query.format == "json":
        data, mime = export_json(report), "application/json"
    else:
        data, mime = service.export_csv(report), "text/csv"
    return Response(data, media_type=mime, headers={
        "Content-Disposition": f'attachment; filename="uc4-report.{query.format}"'
    })
