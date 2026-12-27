"""What the demo may ship (contract D12, reference/licence.md)."""
import json
import re
from pathlib import Path

import pytest

pytest.importorskip("olist.export")
REPO = Path(__file__).resolve().parents[2]
DATA = REPO / "demo" / "data"
ALLOWED = {"days_late", "review_score", "customer_state", "purchase_month", "high_late_month",
           "answered_before_arrival", "fault_strict", "fault_default", "fault_lenient", "seller_key",
           "promised_days", "actual_days", "main_category", "distance_band"}
ATTR = ("Data: Brazilian E-Commerce Public Dataset by Olist (Kaggle, olistbr/brazilian-ecommerce), "
        "CC BY-NC-SA 4.0. Derived tables are shared under the same licence. "
        "Not affiliated with or endorsed by Olist.")
HEX32 = re.compile(r"\b[0-9a-f]{32}\b")


def files():
    fs = [p for p in DATA.rglob("*") if p.is_file()]
    assert fs, "demo/data is empty"
    return fs


def test_size():
    assert sum(p.stat().st_size for p in files()) < 5 * 1024 * 1024


def test_attribution():
    assert (DATA / "ATTRIBUTION.txt").read_text(encoding="utf-8").strip().startswith(ATTR)
    for page in (REPO / "demo").glob("*.html"):
        assert ATTR in page.read_text(encoding="utf-8"), page.name


def test_parquet_columns():
    import duckdb
    pq = [p for p in files() if p.suffix == ".parquet"]
    for p in pq:
        names = {r[0] for r in duckdb.connect().execute(f"describe select * from read_parquet('{p.as_posix()}')").fetchall()}
        assert names <= ALLOWED, (p.name, names - ALLOWED)


def test_no_ids_or_text():
    for p in files():
        if p.suffix in (".json", ".csv", ".txt", ".js", ".sql"):
            t = p.read_text(encoding="utf-8")
            assert not HEX32.search(t), f"{p.name} contains a 32-hex id"
            for bad in ("review_comment", "customer_unique_id", "zip_code", "geolocation_lat", "customer_city"):
                assert bad not in t, (p.name, bad)
        elif p.suffix == ".parquet":
            import duckdb
            rows = duckdb.connect().execute(f"select * from read_parquet('{p.as_posix()}') limit 2000").fetchall()
            assert not any(isinstance(v, str) and HEX32.fullmatch(v) for r in rows for v in r), p.name


def test_manifest():
    m = json.loads((DATA / "manifest.json").read_text(encoding="utf-8"))
    assert m["licence"] == "CC BY-NC-SA 4.0"
    assert m["source_sha256"], "manifest must record the raw SHA256SUMS digest"
    listed = set(m["files"])
    actual = {p.relative_to(DATA).as_posix() for p in files()} - {"manifest.json"}
    assert listed == actual
