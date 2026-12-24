"""Общий экран, состояние выбранного снимка и вызовы reporting.service."""

import json
import os
from datetime import date, timedelta
from html import escape
from pathlib import Path

import pandas as pd
import streamlit as st

from . import charts
from .details import open_detail, render_details, reset_detail
from .filters import (
    CATEGORIES, author_label, interval_name, make_filters, number, percent, scope_name, utc_text,
)
from .styles import COLORS, apply_styles

EXAMPLES = Path(__file__).resolve().parents[1] / "examples"
PAGES = {
    "Обзор": "dashboard", "AI-агенты": "smart_toy", "Проекты": "folder_open",
    "Релизы": "sell", "Детализация": "table_rows",
}


def _demo(name: str) -> dict:
    return json.loads((EXAMPLES / f"{name}.json").read_text(encoding="utf-8"))


def _navigate(page: str) -> None:
    st.session_state.page = page


def _apply(filters: dict) -> None:
    state = st.session_state
    state.applied = filters
    for key in ("report", "csv", "export_error"):
        state.pop(key, None)
    reset_detail()


def _reset(project_id=None) -> None:
    for key in ("scope", "mode", "tag", "days"):
        st.session_state.pop(key, None)
    if project_id:
        st.session_state.scope = ("project_id", project_id)
    _apply(make_filters(project_id=project_id))


def _change_scope() -> None:
    for key in ("mode", "tag", "detail_mr"):
        st.session_state.pop(key, None)


def _open_release(project_id: int, tag: str) -> None:
    state = st.session_state
    state.scope = ("project_id", project_id)
    state.mode = "Релиз"
    state.tag = tag
    _apply(make_filters(project_id=project_id, tag=tag))
    _navigate("Обзор")


def _release_actions(catalog: dict, projects: dict) -> None:
    filters = st.session_state.applied
    project_id = filters["project_id"]
    versions = {
        (r["project_id"], r["tag"]): f'{projects[r["project_id"]]} · {r["tag"]}'
        for r in catalog["releases"]
        if project_id is None or r["project_id"] == project_id
    }
    if versions:
        if filters["start"] or filters["group_id"]:
            st.caption("Переход к полному релизу заменит фильтры периода и группы.")
        short_tags = all(len(tag) <= 24 and tag.replace(".", "").replace("-", "").isalnum()
                         for _, tag in versions)
        if short_tags and len(versions) <= 3 and len({pid for pid, _ in versions}) == 1:
            with st.container(horizontal=True):
                for pid, tag in versions:
                    st.button(f"Открыть {tag}", key=f"release_{pid}_{tag}",
                              on_click=_open_release, args=(pid, tag))
        else:
            choice = st.selectbox("Проект и версия из каталога", list(versions),
                                  format_func=versions.get, key="release_choice")
            st.button("Открыть релиз", on_click=_open_release, args=choice)
    if filters["release_tag"]:
        st.button("Показать всю историю проекта", on_click=_reset, args=(project_id,))


def _filters(catalog: dict) -> None:
    choices = {("all", None): "Все проекты"}
    for kind, field, prefix in (("projects", "project_id", ""), ("groups", "group_id", "Группа · ")):
        for item in catalog[kind]:
            identity = item[field]
            choices[field, identity] = f"{prefix}{item['name']} · {identity}"
    field, identity = st.selectbox("Область", list(choices), format_func=choices.get,
                                   key="scope", on_change=_change_scope)
    project = identity if field == "project_id" else None
    group = identity if field == "group_id" else None
    tags = [r["tag"] for r in catalog["releases"] if r["project_id"] == project]
    modes = ["Вся история", "Период"]
    if tags:
        modes.append("Релиз")
    mode = st.selectbox("Время", modes, key="mode")
    tag = days = None
    if mode == "Релиз":
        tag = st.selectbox("Версия", tags, key="tag")
    elif mode == "Период":
        last = date.fromisoformat(catalog["captured_at"][:10])
        days = st.date_input("Дни включительно, UTC", (last - timedelta(days=6), last),
                             key="days", format="DD.MM.YYYY", min_value=date(1970, 1, 1))
    if st.button("Применить", type="primary", width="stretch", icon=":material/check:"):
        try:
            _apply(make_filters(project, group, tag, days))
        except ValueError as exc:
            st.error(str(exc))
    st.button("Сбросить", on_click=_reset, icon=":material/restart_alt:", width="stretch")


def _sidebar(catalog: dict, demo: bool) -> None:
    with st.sidebar:
        st.html('<div class="brand"><i><b></b><b></b><b></b></i>Вклад в код</div>')
        for page, icon in PAGES.items():
            st.button(page, key=f"nav_{icon}", on_click=_navigate, args=(page,),
                      icon=f":material/{icon}:", width="stretch",
                      type="primary" if page == st.session_state.page else "secondary")
        st.divider()
        if demo:
            st.selectbox("Проект", [catalog["projects"][0]["name"]], disabled=True)
            st.selectbox("Релиз", [catalog["releases"][0]["tag"]], disabled=True)
        else:
            _filters(catalog)


def _header(catalog: dict, meta: dict, demo: bool) -> None:
    title = st.session_state.page
    if title == "Обзор":
        title = "Обзор изменений"
    badge = '<span class="demo">Демонстрационные данные</span>' if demo else ""
    filters = meta["filters"]
    pieces = [f'<b>{escape(scope_name(catalog, filters))}</b>', escape(interval_name(filters)),
              f'Снимок {utc_text(meta["captured_at"])} UTC']
    if meta["simulated"]:
        pieces.append("Учебные роли")
    st.html(f'<div class="topline"><strong>{title}</strong>{badge}</div>'
            f'<div class="context">{"<span>·</span>".join(pieces)}</div>')


def _notices(report: dict) -> None:
    summary = report["summary"]
    status = report["meta"]["status"]
    if status == "partial":
        st.warning(f"Данные неполные. Известно операций — {number(summary['total_changes'])}. "
                   f"Неполных MR — {summary['incomplete_mr']}, файлов — {summary['incomplete_files']}.")
    if not summary["total_changes"]:
        if status == "partial":
            st.info("Недостаточно данных для расчёта долей.")
        elif summary["total_mr"]:
            st.info("MR найдены, объём изменений равен нулю. Доли не определены.")
        else:
            st.info("По выбранным условиям MR не найдены.")
    if report["warnings"]:
        with st.expander("Причины и предупреждения", expanded=status == "partial"):
            for warning in report["warnings"]:
                context = []
                if warning.get("project_id"):
                    context.append(f"Проект {warning['project_id']}")
                if warning.get("mr_id"):
                    context.append(f"!{warning['mr_id']}")
                if warning.get("path"):
                    context.append(warning["path"])
                st.text(" · ".join([*context, warning["message"]]))


def _missing_agents(report: dict) -> bool:
    return not report["agents"] and (
        report["summary"]["ai_changes"] > 0
        or any(mr["category"] == "ai" for mr in report["merge_requests"])
    )


def _overview(report: dict) -> None:
    summary = report["summary"]
    total = number(summary["total_changes"])
    agents = "" if _missing_agents(report) else (
        f'<span>AI-агенты · <b>{len(report["agents"])}</b></span>'
    )
    st.html(f'<div class="facts"><span><b>{total}</b> операций</span>'
            f'<span><b>{number(summary["total_mr"])}</b> MR</span>'
            f'{agents}'
            '<span>Операции = добавленные + удалённые строки</span></div>')
    for col, (key, name) in zip(st.columns(3), CATEGORIES.items()):
        with col.container(key="panel_card_" + key):
            share = summary[key + "_percentage"]
            amount = number(summary[key + "_changes"])
            color = COLORS[key]
            st.html(f'<div><b><i class="dot" style="background:{color}"></i>{name}</b>'
                    f'<div class="value">{percent(share)}</div>'
                    f'<div class="caption">{amount} из {total} операций</div>'
                    f'<div class="track"><div style="background:{color};'
                    f'width:{float(share or 0)}%"></div></div></div>')
            st.button("Показать MR", key="show_" + key, on_click=open_detail,
                      args=(key,), icon=":material/arrow_forward:", icon_position="right")
    left, right = st.columns([1, 1.65])
    with left.container(key="panel_donut"):
        charts.distribution(summary)
    with right.container(key="panel_timeline"):
        charts.timeline(report["timeline"])
    st.caption("Категория определяется по метке автора MR в момент создания. "
               "«Неизвестно» включает авторов без однозначной метки.")


def _agents(report: dict) -> None:
    if _missing_agents(report):
        st.info("Разбивка по агентам пока недоступна.")
        st.button("Показать MR категории AI", key="agents_show_ai",
                  on_click=open_detail, args=("ai",))
        return
    agents = sorted(report["agents"], key=lambda a: a["changes"] or 0, reverse=True)
    if not agents:
        st.info("В этой выборке нет размеченных AI-агентов.")
        return
    with st.container(key="panel_agents"):
        st.html('<div class="heading">Операции по агентам</div>')
        charts.agent_bars(agents)
        for agent in agents:
            label, action = st.columns([3, 1])
            name = author_label(agent["author_id"], agent["name"])
            label.text(f"{name} · {number(agent['changes'])} операций · "
                       f"{agent['total_mr']} MR · {percent(agent['share_of_total'])} всех изменений")
            action.button("Показать MR", key=f"agent_{agent['author_id']}",
                          on_click=open_detail, args=("ai", agent["author_id"]))


def _breakdown(title: str, items: list, projects: dict) -> None:
    st.html(f'<div class="heading">{title}</div>')
    if not items:
        st.caption("Нет доступных данных.")
        return
    rows = []
    for item in items:
        summary = item["summary"]
        if "tag" in item:
            row = {"Проект": projects[item["project_id"]], "Релиз": item["tag"]}
        else:
            row = {"Название": item["name"], "ID": item.get("project_id", item.get("group_id"))}
        row.update({"MR": summary["total_mr"], "Операции": summary["total_changes"]})
        for key, name in CATEGORIES.items():
            row[name] = percent(summary[key + "_percentage"])
        rows.append(row)
    st.dataframe(pd.DataFrame(rows), hide_index=True, width="stretch")


def _export(report: dict, service) -> None:
    state = st.session_state
    with st.sidebar:
        st.divider()
        if service and "csv" not in state and not state.get("export_error"):
            try:
                state.csv = service.export_csv(report)
            except Exception:
                state.export_error = True
        st.download_button("Скачать весь отчёт CSV", data=state.get("csv", b""),
                           file_name="uc4-report.csv", mime="text/csv", width="stretch",
                           disabled="csv" not in state, on_click="ignore",
                           icon=":material/download:")
        if not service:
            st.caption("Экспорт доступен при подключении сервиса отчётов.")
        elif state.get("export_error"):
            st.warning("Не удалось подготовить CSV.")
            st.button("Повторить экспорт", on_click=state.pop, args=("export_error",))
        else:
            st.caption("CSV учитывает фильтры отчёта. Поиск в детализации на него не влияет.")


def render_app(db_path: str, dataset_id: str) -> None:
    apply_styles()
    state = st.session_state
    demo = os.getenv("UC4_DEMO") == "1"
    source = (demo, db_path, dataset_id)
    if state.get("source") != source:
        state.source = source
        state.pop("catalog", None)
        state.page = "Обзор"
        _reset()
    if not demo and not (db_path and dataset_id):
        st.info("Укажите UC4_DB_PATH и UC4_DATASET_ID для сохранённого снимка "
                "или включите пример через UC4_DEMO=1.")
        return

    service = None
    try:
        if not demo:
            from reporting import service
        if "catalog" not in state:
            with st.spinner("Загружаем каталог…"):
                state.catalog = _demo("catalog") if demo else service.get_catalog(db_path, dataset_id)
        catalog = state.catalog
        _sidebar(catalog, demo)
        if "report" not in state:
            with st.spinner("Загружаем отчёт…"):
                if demo:
                    state.report = _demo("report")
                else:
                    state.report = service.get_report(db_path, dataset_id, state.applied.copy())
    except Exception as exc:
        state.pop("report", None)
        state.pop("csv", None)
        if isinstance(exc, ImportError):
            st.error("Для рабочего запуска подключите reporting.service и его зависимости.")
        elif isinstance(exc, LookupError):
            st.error("Снимок или выбранный объект не найден. Проверьте параметры.")
        else:
            st.error("Не удалось загрузить данные. Проверьте источник и параметры отчёта.")
        st.button("Повторить", on_click=state.pop, args=("catalog", None))
        return

    report = state.report
    _header(catalog, report["meta"], demo)
    _notices(report)
    _export(report, service)
    projects = {p["project_id"]: f"{p['name']} · {p['project_id']}" for p in catalog["projects"]}
    if state.page == "Обзор":
        _overview(report)
    elif state.page == "AI-агенты":
        _agents(report)
    elif state.page == "Проекты":
        _breakdown("Проекты", report["projects"], projects)
        _breakdown("Группы с учётом вложенных проектов", report["groups"], projects)
    elif state.page == "Релизы":
        _breakdown("Сравнение версий", report["releases"], projects)
        if not demo:
            _release_actions(catalog, projects)
    else:
        render_details(report, projects)
