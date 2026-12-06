"""Helpers for selecting documents from the corpus manifest."""
from __future__ import annotations

import csv
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
MANIFEST = ROOT / "data" / "manifest.csv"
REGIONS = ROOT / "config" / "regions.yaml"


def province_doc_ids(level: str = "province") -> set[str]:
    """Return document IDs whose manifest level matches ``level``."""
    with MANIFEST.open(encoding="utf-8", newline="") as fh:
        return {
            row["doc_id"]
            for row in csv.DictReader(fh)
            if row.get("level") == level
        }


def analysis_doc_ids(level: str = "province") -> set[str]:
    """Return manifest IDs at ``level`` within the declared analysis years."""
    with REGIONS.open(encoding="utf-8") as fh:
        years = yaml.safe_load(fh)["years"]
    return {
        doc_id
        for doc_id in province_doc_ids(level)
        if years["from"] <= int(doc_id[-4:]) <= years["to"]
    }
