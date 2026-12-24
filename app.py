"""Запуск отчёта UC-4 через python -m streamlit run app.py."""

import os

import streamlit as st

from interface.dashboard import render_app


if __name__ == "__main__":
    st.set_page_config(
        page_title="Вклад AI · Аналитика GitLab",
        page_icon=":material/analytics:",
        layout="wide",
        initial_sidebar_state="auto",
    )
    render_app(os.getenv("UC4_DB_PATH", ""), os.getenv("UC4_DATASET_ID", ""))
