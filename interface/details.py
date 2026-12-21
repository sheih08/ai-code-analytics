from html import escape

import pandas as pd
import streamlit as st

from .filters import CATEGORIES, mr_key, number, select_details, utc_text, valid_url


def reset_detail(category=None, author=None) -> None:
    st.session_state["detail_category"] = category
    st.session_state["detail_author"] = author
    st.session_state["detail_path"] = ""
    st.session_state.pop("detail_mr", None)


def open_detail(category: str, author: int | None = None) -> None:
    reset_detail(category, author)
    st.session_state["page"] = "Детализация"


def file_ranking(records: list, files: list, projects: dict) -> pd.DataFrame:
    ai = {mr_key(mr) for mr in records if mr["category"] == "ai"}
    rows = [{
        "Проект": projects[f["project_id"]], "Файл": f["path"],
        "Добавлено": f["additions"], "Удалено": f["deletions"],
    } for f in files if f["complete"] and mr_key(f) in ai]
    if not rows:
        return pd.DataFrame()
    table = pd.DataFrame(rows).groupby(["Проект", "Файл"], as_index=False).sum()
    table["Операции AI"] = table["Добавлено"] + table["Удалено"]
    return table.sort_values("Операции AI", ascending=False, kind="stable")


def render_details(report: dict, projects: dict) -> None:
    st.caption("Поиск внутри текущего отчёта. Сводка и состав CSV сохраняются.")
    names = {agent["author_id"]: agent["name"] for agent in report["agents"]}

    def author_name(identity):
        if identity is None:
            return "Автор неизвестен"
        return names.get(identity) or f"ID {identity}"

    categories, authors, search = st.columns([1, 1, 1.4])
    category = categories.selectbox(
        "Категория", [None, *CATEGORIES], key="detail_category", placeholder="Все категории",
        format_func=lambda key: CATEGORIES.get(key, "Все категории"),
    )
    author_ids = sorted({m["author_id"] for m in report["merge_requests"]
                         if m["author_id"] is not None})
    author = authors.selectbox(
        "Автор", [None, *author_ids], key="detail_author", placeholder="Все авторы",
        format_func=lambda key: author_name(key) if key else "Все авторы",
    )
    path = search.text_input("Путь к файлу", key="detail_path", placeholder="Например, src/")
    st.button("Сбросить поиск", on_click=reset_detail, icon=":material/filter_alt_off:")
    records, files = select_details(report, category, author, path)
    if not records:
        st.info("По этим условиям MR не найдены.")
        return
    st.html(f'<div class="heading">Запросы на слияние · {len(records)}</div>')
    st.dataframe(pd.DataFrame([{
        "Проект": projects[m["project_id"]], "MR": f"!{m['mr_id']}",
        "Автор": author_name(m["author_id"]), "Категория": CATEGORIES[m["category"]],
        "Слияние, UTC": utc_text(m["merged_at"]), "Операции": number(m["changes"]),
        "Данные": "Полные" if m["complete"] else "Частичные",
    } for m in records]), width="stretch", hide_index=True)
    by_key = {mr_key(m): m for m in records}
    if st.session_state.get("detail_mr") not in by_key:
        st.session_state.pop("detail_mr", None)
    selected = st.selectbox(
        "Открыть MR", list(by_key), key="detail_mr",
        format_func=lambda k: f"{projects[k[0]]} · !{k[1]} · {author_name(by_key[k]['author_id'])}",
    )
    mr = by_key[selected]
    with st.container(key="panel_mr"):
        st.html(f'<div class="heading">!{mr["mr_id"]} · '
                f'{escape(author_name(mr["author_id"]))} · {CATEGORIES[mr["category"]]}</div>')
        tags = ", ".join(mr["release_tags"]) or "—"
        source = mr["label_source"] or "Нет однозначной метки"
        st.text(f"Слияние (UTC)  {utc_text(mr['merged_at'])}    ·    Релизы  {tags}"
                f"    ·    Основание  {source}")
        url = mr.get("web_url")
        if valid_url(url):
            st.link_button("Открыть MR в GitLab", url, icon=":material/open_in_new:")
        if not mr["complete"]:
            st.warning("Изменения этого MR доступны частично.")
        rows = [{"Файл": f["path"], "Добавлено": number(f["additions"]),
                 "Удалено": number(f["deletions"]),
                 "Данные": "Полные" if f["complete"] else "Частичные"}
                for f in files if mr_key(f) == selected]
        if rows:
            st.dataframe(rows, hide_index=True, width="stretch")
        else:
            st.caption("Нет доступных файлов.")
    ranking = file_ranking(records, files, projects)
    if not ranking.empty:
        st.html('<div class="heading">Файлы по известному объёму изменений AI</div>')
        st.dataframe(ranking, hide_index=True, width="stretch")
