"""Helpers for selecting documents from the corpus manifest."""
from __future__ import annotations

import csv
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
MANIFEST = ROOT / "data" / "manifest.csv"


def province_doc_ids(level: str = "province") -> set[str]:
    """Return document IDs whose manifest level matches ``level``."""
    with MANIFEST.open(encoding="utf-8", newline="") as fh:
        return {
            row["doc_id"]
            for row in csv.DictReader(fh)
            if row.get("level") == level
        }
