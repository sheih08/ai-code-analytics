from __future__ import annotations

from typing import Any

from analytics.diff_parser import count_diff_lines, measure_snapshot

__all__ = ["measure_snapshot", "build_report", "count_diff_lines"]


def build_report(selection: dict[str, Any]) -> dict[str, Any]:
    """Точка входа для построения отчёта (будет реализована в PR 2–3)."""
    raise NotImplementedError("build_report будет реализован на следующем этапе (PR 2)")
