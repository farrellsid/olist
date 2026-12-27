"""demo/data/ (contract D12, reference/licence.md).

build() writes:
  - demo/data/cards.json       everything the three cards and the "how we know" fold show:
    the damage curve (days -10..14, n/mean_score/one_star_share), the fault toggle histogram
    and crossings for all three definitions, padding by state with the assumption band, the
    kink grid, and the before-arrival share, plus the baselines section the fold needs
    for the naive gap, the density break and the covariate balance table. Every section is a
    near-verbatim copy of the results/*.json file that produced it (tagged with a "source" key
    naming that file), so cards.json is never a second source for a number. The one exception
    is the damage curve: no other module writes the -10..14 day range to results/ (timing.json's
    by_days_late only runs -3..10), so it is read straight from the damage_curve view (contract
    D8) by one SQL query here.
  - demo/data/cards.js         the same object as cards.json, as `window.CARDS_DATA = ...;`.
    demo/js/*.js are classic scripts loaded via file:// as well as https, and both fetch() of a
    file:// URL and a cross-file ES module import are blocked under file:// in Chromium (null
    origin, no CORS); a plain <script src="data/cards.js"> is not a CORS-gated load either way.
  - demo/data/orders.parquet   one row per analysis order, contract D12's allowed columns only.
    seller_id is re-keyed to a dense integer (1..N, ordered by a salted hash of the id, never
    the id itself); multi-seller orders keep seller_key NULL, as D2 already does for seller_id.
  - demo/data/ATTRIBUTION.txt  reference/licence.md's attribution line, verbatim.
  - demo/data/manifest.json    {licence, source_sha256, files, built_at}.

check() rebuilds cards.json in memory from the same results files and SQL, and passes only if
it is byte-for-byte equal (as parsed JSON) to the file on disk, and the manifest's file list and
hashes are complete and correct. It never re-derives a number a different way: that would make
check() a second implementation to keep in sync, instead of a replay of build()'s own logic.

    python -m olist.export build
    python -m olist.export check
"""
from __future__ import annotations

import hashlib
import json
import sys
from datetime import datetime, timezone

from olist import db, paths

ATTR = ("Data: Brazilian E-Commerce Public Dataset by Olist (Kaggle, olistbr/brazilian-ecommerce), "
        "CC BY-NC-SA 4.0. Derived tables are shared under the same licence. "
        "Not affiliated with or endorsed by Olist.")

# D12: seller_key is a dense re-key, never the Olist id. The salt is a fixed constant so the
# re-key is reproducible across rebuilds (check() must see the same keys build() wrote), while
# still being unguessable from the id itself without it.
SELLER_KEY_SALT = "olist-demo-seller-key-v1"

# Contract D9, the same literal list sql/40_padding_whatif.sql uses.
HIGH_LATE_MONTHS = ("2017-11", "2018-02", "2018-03")

DAMAGE_CURVE_DAYS = range(-10, 15)   # cards.json's damage curve; the view itself clamps to [-30, 20]

RESULTS_FILES = ("timing.json", "fault.json", "padding.json", "kink.json", "baselines.json")

DEMO_DATA = paths.DEMO / "data"

DAMAGE_CURVE_SQL = ("select d, n, mean_score, one_star_share from damage_curve "
                     "where d between ? and ? order by d")

ORDERS_SQL = f"""
    WITH seller_key_map AS (
        SELECT seller_id,
               ROW_NUMBER() OVER (ORDER BY md5(seller_id || '{SELLER_KEY_SALT}')) AS seller_key
        FROM (SELECT DISTINCT seller_id FROM analysis_orders WHERE seller_id IS NOT NULL)
    )
    SELECT
        a.days_late,
        a.review_score,
        a.customer_state,
        a.purchase_month,
        (a.purchase_month IN {HIGH_LATE_MONTHS!r}) AS high_late_month,
        rt.answered_before_arrival,
        lf.fault_strict,
        lf.fault_default,
        lf.fault_lenient,
        skm.seller_key,
        a.promised_days,
        a.actual_days,
        a.main_category,
        si.distance_band
    FROM analysis_orders a
    LEFT JOIN review_timing rt ON rt.order_id = a.order_id
    LEFT JOIN late_fault lf ON lf.order_id = a.order_id
    LEFT JOIN slope_inputs si ON si.order_id = a.order_id
    LEFT JOIN seller_key_map skm ON skm.seller_id = a.seller_id
"""


def _load_results(name: str) -> dict:
    return json.loads((paths.RESULTS / name).read_text(encoding="utf-8"))


def _damage_curve(con) -> list[dict]:
    rows = con.execute(
        DAMAGE_CURVE_SQL, [DAMAGE_CURVE_DAYS.start, DAMAGE_CURVE_DAYS.stop - 1]
    ).fetchall()
    return [{"d": d, "n": n, "mean_score": m, "one_star_share": s} for d, n, m, s in rows]


def _cards(con) -> dict:
    cards = {
        "damage_curve": {
            "source": "damage_curve view (sql/22_damage_curve.sql, contract D8)",
            "days": _damage_curve(con),
        },
    }
    for name in RESULTS_FILES:
        key = name[:-len(".json")]
        cards[key] = {"source": f"results/{name}", **_load_results(name)}
    return cards


def _write_orders_parquet(con) -> None:
    out = (DEMO_DATA / "orders.parquet").as_posix()
    con.execute(f"COPY ({ORDERS_SQL}) TO '{out}' (FORMAT PARQUET, COMPRESSION ZSTD)")


def _cards_js_text(cards: dict) -> str:
    # demo/js/*.js are classic scripts, not ES modules, and index.html is opened straight
    # from file:// as well as GitHub Pages. Chrome refuses both fetch() of a file:// resource
    # and any cross-file ES module import under file:// (null origin, no CORS) - the loader
    # that never fails either way is a plain <script src="data/cards.js"> that assigns a global,
    # exactly like <script src="js/...">. cards.json stays the plain-JSON artifact; this is a
    # mechanical rewrap of the same bytes for the browser to load without a fetch call.
    return "window.CARDS_DATA = " + json.dumps(cards, indent=2) + ";\n"


def _write_attribution() -> None:
    (DEMO_DATA / "ATTRIBUTION.txt").write_text(ATTR + "\n", encoding="utf-8")


def _demo_files() -> set[str]:
    return {p.relative_to(DEMO_DATA).as_posix() for p in DEMO_DATA.rglob("*")
            if p.is_file() and p.name != "manifest.json"}


def _source_sha256() -> str:
    return hashlib.sha256(paths.SHA256SUMS.read_bytes()).hexdigest()


def _write_manifest() -> None:
    manifest = {
        "licence": "CC BY-NC-SA 4.0",
        "source_sha256": _source_sha256(),
        "files": sorted(_demo_files()),
        "built_at": datetime.now(timezone.utc).isoformat(),
    }
    (DEMO_DATA / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")


def build(con=None, write: bool = True) -> dict:
    con = con or db.connect()
    cards = _cards(con)

    if write:
        DEMO_DATA.mkdir(parents=True, exist_ok=True)
        (DEMO_DATA / "cards.json").write_text(json.dumps(cards, indent=2), encoding="utf-8")
        (DEMO_DATA / "cards.js").write_text(_cards_js_text(cards), encoding="utf-8")
        _write_orders_parquet(con)
        _write_attribution()
        _write_manifest()   # last: its own file list must include everything written above
    return cards


def check(con=None) -> bool:
    con = con or db.connect()
    fresh = build(con=con, write=False)

    cards_path = DEMO_DATA / "cards.json"
    if not cards_path.exists():
        print("CHECK FAIL: demo/data/cards.json missing")
        return False
    on_disk = json.loads(cards_path.read_text(encoding="utf-8"))
    if on_disk != fresh:
        print("CHECK FAIL: demo/data/cards.json does not match a fresh rebuild from results/")
        return False

    cards_js_path = DEMO_DATA / "cards.js"
    if not cards_js_path.exists():
        print("CHECK FAIL: demo/data/cards.js missing")
        return False
    if cards_js_path.read_text(encoding="utf-8") != _cards_js_text(fresh):
        print("CHECK FAIL: demo/data/cards.js does not match a fresh rebuild from results/")
        return False

    manifest_path = DEMO_DATA / "manifest.json"
    if not manifest_path.exists():
        print("CHECK FAIL: demo/data/manifest.json missing")
        return False
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    if manifest.get("licence") != "CC BY-NC-SA 4.0":
        print("CHECK FAIL: manifest.json licence is not CC BY-NC-SA 4.0")
        return False
    if manifest.get("source_sha256") != _source_sha256():
        print("CHECK FAIL: manifest.json source_sha256 does not match RAW/SHA256SUMS.txt")
        return False
    if set(manifest.get("files", [])) != _demo_files():
        print("CHECK FAIL: manifest.json files list does not match demo/data/")
        return False

    print("CHECK OK: export")
    return True


def main(argv):
    if argv[:1] == ["build"]:
        build()
        print(f"wrote {DEMO_DATA / 'cards.json'}, cards.js, orders.parquet, ATTRIBUTION.txt, manifest.json")
        return 0
    if argv[:1] == ["check"]:
        return 0 if check() else 1
    print("usage: python -m olist.export build|check")
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
