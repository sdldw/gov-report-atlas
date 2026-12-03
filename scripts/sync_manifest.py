"""Rebuild data/manifest.csv so it matches exactly what we parsed.

Rules:
  * keep rows whose parsed text is at least ``--min-chars`` long
  * drop rows whose parsed text is missing or too short
  * for a parsed doc with no manifest row, recover its URL from the probe files

The last rule matters because a document can be downloaded and parsed while its
manifest row was previously dropped; the probe outputs still remember the URL.

Usage:
    python scripts/sync_manifest.py
    python scripts/sync_manifest.py --min-chars 3000
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT / "data" / "manifest.csv"
PROBE_DIR = ROOT / "data" / "probe"
TEXT_DIR = ROOT / "data" / "interim" / "text"

PROBE_FILES = [
    "rendered_links_live.csv",
    "rendered_links.csv",
    "viable.csv",
    "candidates.csv",
]

COLUMNS = [
    "doc_id", "code", "name", "level", "year", "kind",
    "url", "path", "sha256", "bytes", "status", "http_code", "fetched_at",
]


def sha256_of(path: Path) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def load_url_map() -> dict[str, dict]:
    """doc_id -> {url, name} from every probe output we have."""
    urls: dict[str, dict] = {}
    for name in PROBE_FILES:
        path = PROBE_DIR / name
        if not path.exists():
            continue
        with open(path, encoding="utf-8") as fh:
            for row in csv.DictReader(fh):
                if not row.get("url", "").startswith(("http://", "https://")):
                    continue
                doc_id = f"{row['code']}_{row['year']}"
                urls.setdefault(doc_id, {"url": row["url"], "name": row.get("name", "")})
    return urls


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--min-chars", type=int, default=3000)
    args = ap.parse_args()

    chars = {p.stem: json.loads(p.read_text(encoding="utf-8"))["n_chars"]
             for p in TEXT_DIR.glob("*.json")}
    usable = {k for k, v in chars.items() if v >= args.min_chars}

    with open(MANIFEST, encoding="utf-8") as fh:
        current = {r["doc_id"]: r for r in csv.DictReader(fh)}
    urls = load_url_map()

    kept: dict[str, dict] = {}
    recovered = 0
    unrecoverable = []

    for doc_id in sorted(usable):
        row = current.get(doc_id)
        if row is None:
            info = urls.get(doc_id)
            if not info:
                unrecoverable.append(doc_id)
                continue
            code, year = doc_id.split("_")
            raw = next(iter((ROOT / "data" / "raw").glob(f"{doc_id}.*")), None)
            row = {
                "doc_id": doc_id, "code": code, "name": info["name"],
                "level": "province", "year": year, "kind": "work_report",
                "url": info["url"],
                "path": str(raw.relative_to(ROOT)) if raw else "",
                "sha256": sha256_of(raw) if raw else "",
                "bytes": str(raw.stat().st_size) if raw else "",
                "status": "ok", "http_code": "", "fetched_at": "",
            }
            recovered += 1
        kept[doc_id] = row

    dropped = sorted(set(current) - set(kept))
    rows = sorted(kept.values(), key=lambda r: (r["code"], r["year"]))
    with open(MANIFEST, "w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=COLUMNS)
        writer.writeheader()
        writer.writerows(rows)

    print(f"recovered={recovered} dropped={len(dropped)} unrecoverable={len(unrecoverable)}")
    if unrecoverable:
        print(f"  no url for: {unrecoverable[:8]}")
    print(f"documents={len(rows)} provinces={len({r['code'] for r in rows})}")


if __name__ == "__main__":
    main()
