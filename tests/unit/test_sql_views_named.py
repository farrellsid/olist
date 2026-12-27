"""Every view file sql/NN_<view>.sql (except 00_raw) is named in at least one test file."""
from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def test_every_view_is_named_in_a_test():
    views = [re.sub(r"^\d\d_", "", p.stem) for p in sorted((ROOT / "sql").glob("*.sql"))
             if p.stem != "00_raw"]
    texts = "\n".join(p.read_text(encoding="utf-8") for p in (ROOT / "tests").rglob("test_*.py")
                      if p.name != Path(__file__).name)
    assert views, "no views in sql/"
    missing = [v for v in views if not re.search(r"\b" + re.escape(v) + r"\b", texts)]
    assert not missing, f"views with no test naming them: {missing}"
