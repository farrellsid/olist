"""One DuckDB connection per test session (olist.db builds every view)."""
import pytest


@pytest.fixture(scope="session")
def con():
    db = pytest.importorskip("olist.db")
    from olist import paths
    if not paths.SHA256SUMS.exists():
        pytest.skip("pinned data not on E:")
    return db.connect()
