from datetime import date

import plotly.graph_objects as go
import streamlit as st

from .filters import CATEGORIES, author_label, number, percent
from .styles import COLORS


def _show(fig: go.Figure, height: int) -> None:
    fig.update_layout(
        height=height, margin=dict(l=8, r=12, t=8, b=8),
        paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
        font=dict(color="#61718a", size=13, family="Arial, sans-serif"),
        hoverlabel=dict(bgcolor="white", font_color="#182338"),
        showlegend=False,
    )
    st.plotly_chart(fig, theme=None, width="stretch", config={
        "displayModeBar": False, "scrollZoom": False, "responsive": True,
    })


def distribution(summary: dict) -> None:
    st.html('<div class="heading">Распределение изменений</div>')
    if not summary["total_changes"]:
        st.info("Нет известного объёма для диаграммы.")
        return
    fig = go.Figure(go.Pie(
        values=[summary[f"{c}_changes"] for c in CATEGORIES],
        labels=list(CATEGORIES.values()), hole=0.75, sort=False, direction="clockwise",
        text=[percent(summary[f"{c}_percentage"]) for c in CATEGORIES],
        textinfo="none", marker=dict(colors=list(COLORS.values()),
                                     line=dict(color="white", width=3)),
        hovertemplate="%{label} · %{text}<br>%{value} операций<extra></extra>",
    ))
    total = number(summary["total_changes"])
    fig.add_annotation(text=f"<b>{total}</b>", showarrow=False, x=0.5, y=0.56,
                       font=dict(size=29, color="#192338"))
    fig.add_annotation(text="операций", showarrow=False, x=0.5, y=0.37)
    _show(fig, 158)
    legend = []
    for key, label in CATEGORIES.items():
        value = percent(summary[f"{key}_percentage"])
        legend.append(f'<div class="pair"><span><i class="dot" style="background:'
                      f'{COLORS[key]}"></i>{label}</span><b>{value}</b></div>')
    st.html("".join(legend))


def timeline_figure(rows: list) -> go.Figure:
    dates, values, tips = [], [], []
    previous = None
    for row in sorted(rows, key=lambda r: r["date"]):
        day = date.fromisoformat(row["date"])
        if previous and (day - previous).days > 1:
            dates.append(None)
            values.append(None)
            tips.append("")
        dates.append(day)
        values.append(row["ai_percentage"])
        tips.append(f"{day:%d.%m.%Y} · {percent(row['ai_percentage'])} объёма изменений")
        previous = day
    fig = go.Figure(go.Scatter(
        x=dates, y=values, mode="lines+markers", connectgaps=False,
        text=tips, hovertemplate="%{text}<extra></extra>",
        line=dict(color=COLORS["ai"], width=3),
        marker=dict(size=10, line=dict(width=2, color="white")),
    ))
    ticks = [day for day in dates if day]
    fig.update_xaxes(type="date", showgrid=False, fixedrange=True, tickformat="%d.%m", automargin=True,
                     tickvals=ticks if len(ticks) <= 6 else None, nticks=6)
    fig.update_yaxes(range=[-5, 105], dtick=25, ticksuffix=" %", fixedrange=True, automargin=True,
                     gridcolor="#e8ebf3", zeroline=False)
    return fig


def timeline(rows: list) -> None:
    st.html('<div class="heading">Доля AI по дням</div>')
    if not any(r["ai_percentage"] is not None for r in rows):
        st.info("Нет данных о доле AI по дням.")
        return
    _show(timeline_figure(rows), 226)
    st.html('<div class="caption">Доля от объёма изменений за день слияния, UTC</div>')


def agent_bars(agents: list) -> None:
    if not agents:
        return
    fig = go.Figure(go.Bar(
        x=[a["changes"] for a in agents], y=[str(a["author_id"]) for a in agents],
        text=[number(a["changes"]) for a in agents], textposition="auto",
        orientation="h", marker_color=COLORS["ai"], width=0.54,
        hovertemplate="%{text} операций<extra></extra>",
    ))
    fig.update_yaxes(type="category", autorange="reversed", fixedrange=True, automargin=True,
                     tickvals=[str(a["author_id"]) for a in agents],
                     ticktext=[author_label(a["author_id"], a["name"]) for a in agents])
    fig.update_xaxes(rangemode="tozero", fixedrange=True, gridcolor="#e8ebf3", automargin=True)
    _show(fig, max(145, 48 * len(agents) + 60))
