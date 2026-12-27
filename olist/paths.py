"""Where data lives. D: is nearly full, so every dataset, cache and large
output lives on E:. Code must take paths from here, never hard-code data paths.

Override with the OLIST_DATA environment variable only for tests on synthetic data.
"""
from __future__ import annotations

import os
from pathlib import Path

DATA_ROOT = Path(os.environ.get("OLIST_DATA", "E:/career-projects/olist"))
RAW = DATA_ROOT / "raw"                 # pinned Kaggle CSVs, read-only, hashes in RAW/SHA256SUMS.txt
PROCESSED = DATA_ROOT / "processed"     # anything derived and large (gitignored, on E:)
CACHE = DATA_ROOT / "cache"
SHA256SUMS = RAW / "SHA256SUMS.txt"

REPO = Path(__file__).resolve().parent.parent
SQL = REPO / "sql"                      # one view per file, run in filename order by olist.db
REFERENCE = REPO / "reference"          # definitions and contracts
RESULTS = REPO / "results"              # small committed outputs (aggregates only)
DEMO = REPO / "demo"                    # static GitHub Pages demo
