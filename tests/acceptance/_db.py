"""Helpers for the acceptance tests."""
from __future__ import annotations

import re
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]


def need_sql(*views: str) -> None:
    """Skip while a view's SQL file does not exist."""
    names = {re.sub(r"^\d\d_", "", p.stem) for p in (REPO / "sql").glob("*.sql")}
    missing = [v for v in views if v not in names]
    if missing:
        pytest.skip(f"view(s) not built yet: {missing}")


def cols(con, view: str) -> set[str]:
    return {r[0] for r in con.execute(f"describe {view}").fetchall()}


def scalar(con, sql: str):
    return con.execute(sql).fetchone()[0]
