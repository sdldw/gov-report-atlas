"""Manifest-driven, polite, resumable downloader.

manifest.csv is the single source of truth. Every finished document is
checkpointed immediately, so a crash never loses more than one row.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import logging
import random
import re
import time
from pathlib import Path
from urllib.parse import urljoin

import requests

ROOT = Path(__file__).resolve().parents[2]
MANIFEST = ROOT / "data" / "manifest.csv"
RAW = ROOT / "data" / "raw"
LOGS = ROOT / "logs"

COLUMNS = [
    "doc_id", "code", "name", "level", "year", "kind",
    "url", "path", "sha256", "bytes", "status", "http_code", "fetched_at",
]
PAGE_HTML_RE = re.compile(r'createPageHTML\(\s*(\d+)\s*,\s*0\s*,\s*["\']([^"\']+)["\']\s*,\s*["\']([^"\']+)["\']\s*\)')
PAGE_BREAK = b"\n<!-- GRA_PAGE_BREAK -->\n"

LOG = logging.getLogger(__name__)


def setup_logging() -> None:
    LOGS.mkdir(parents=True, exist_ok=True)
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(message)s",
        handlers=[
            logging.FileHandler(LOGS / "fetch.log", encoding="utf-8"),
            logging.StreamHandler(),
        ],
    )


def sha256_of(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def read_manifest() -> list[dict]:
    if not MANIFEST.exists():
        raise SystemExit(f"missing {MANIFEST}; run scripts/build_regions.py first")
    with open(MANIFEST, newline="", encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


def write_manifest(rows: list[dict]) -> None:
    with open(MANIFEST, "w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=COLUMNS)
        writer.writeheader()
        writer.writerows(rows)


def guess_ext(url: str, content_type: str) -> str:
    if "pdf" in content_type.lower() or url.lower().endswith(".pdf"):
        return ".pdf"
    if "html" in content_type.lower() or url.lower().endswith((".html", ".htm", ".shtml")):
        return ".html"
    return ".bin"


def _fetch_paginated_html(session: requests.Session, first_url: str, first_bytes: bytes) -> bytes:
    """Follow TRS createPageHTML(N, 0, name, ext) pagination when present."""
    match = PAGE_HTML_RE.search(first_bytes.decode("utf-8", "ignore"))
    if not match:
        return first_bytes
    count = int(match.group(1))
    if not (1 < count <= 20):
        return first_bytes
    stem, ext = match.group(2), match.group(3)
    chunks = [first_bytes]
    for idx in range(1, count):
        next_url = urljoin(first_url, f"{stem}_{idx}.{ext}")
        try:
            resp = session.get(next_url, timeout=60)
            if resp.status_code == 200 and len(resp.content) > 512:
                chunks.append(resp.content)
        except Exception as exc:  # noqa: BLE001
            LOG.warning("pagination fetch failed (%s): %s", next_url, exc)
            break
    return PAGE_BREAK.join(chunks)


def _download_ranged(session: requests.Session, url: str, total: int, tmp: Path,
                     chunk_size: int = 512 * 1024) -> bool:
    """Download a large binary file in byte-range chunks with per-chunk retries."""
    with open(tmp, "wb") as fh:
        offset = 0
        while offset < total:
            end = min(offset + chunk_size - 1, total - 1)
            ok = False
            for attempt in range(1, 5):
                try:
                    resp = session.get(
                        url,
                        headers={"Range": f"bytes={offset}-{end}"},
                        timeout=30,
                    )
                    if resp.status_code in (200, 206):
                        data = resp.content
                        if resp.status_code == 200 and len(data) == total:
                            fh.seek(0)
                            fh.write(data)
                            return True
                        fh.write(data[: end - offset + 1])
                        ok = True
                        break
                except Exception as exc:  # noqa: BLE001
                    LOG.warning("range %d-%d attempt %d failed: %s", offset, end, attempt, exc)
                    time.sleep(attempt)
            if not ok:
                return False
            offset = end + 1
    return True


def download(session: requests.Session, url: str, dest_stem: Path,
             retries: int = 3) -> tuple[bool, int, Path | None]:
    last_code = 0
    for attempt in range(1, retries + 1):
        try:
            head = None
            if url.lower().endswith(".pdf"):
                try:
                    head = session.head(url, timeout=15, allow_redirects=True)
                except Exception:  # noqa: BLE001
                    head = None
            if (
                head is not None
                and head.status_code == 200
                and head.headers.get("Accept-Ranges", "").lower() == "bytes"
                and int(head.headers.get("Content-Length") or 0) > 2_000_000
            ):
                total = int(head.headers["Content-Length"])
                dest = dest_stem.with_suffix(".pdf")
                tmp = dest.with_suffix(".pdf.part")
                if _download_ranged(session, head.url, total, tmp):
                    tmp.replace(dest)
                    return True, 200, dest
                raise RuntimeError("chunked PDF download incomplete")

            resp = session.get(url, timeout=120, stream=True)
            last_code = resp.status_code
            resp.raise_for_status()
            ext = guess_ext(url, resp.headers.get("Content-Type", ""))
            dest = dest_stem.with_suffix(ext)
            tmp = dest.with_suffix(dest.suffix + ".part")
            if ext == ".html":
                content = _fetch_paginated_html(session, resp.url, resp.content)
                tmp.write_bytes(content)
            else:
                with open(tmp, "wb") as fh:
                    for chunk in resp.iter_content(1 << 16):
                        if chunk:
                            fh.write(chunk)
            tmp.replace(dest)
            return True, last_code, dest
        except Exception as exc:  # noqa: BLE001
            LOG.warning("attempt %d/%d failed (%s): %s", attempt, retries, url, exc)
            time.sleep(min(2 ** attempt, 30) + random.random())
    return False, last_code, None


def run(rate: float = 1.5, limit: int = 0, retries: int = 3) -> None:
    setup_logging()
    RAW.mkdir(parents=True, exist_ok=True)
    rows = read_manifest()
    session = requests.Session()
    session.headers.update({
        "User-Agent": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
        ),
        "Accept-Language": "zh-CN,zh;q=0.9",
    })

    todo = [r for r in rows if not (r.get("status") == "ok" and r.get("sha256"))]
    if limit:
        todo = todo[:limit]
    LOG.info("manifest=%d pending=%d", len(rows), len(todo))

    ok = failed = 0
    for row in todo:
        stem = RAW / row["doc_id"]
        if row.get("path") and row.get("sha256"):
            existing = ROOT / row["path"]
            if existing.exists() and sha256_of(existing) == row["sha256"]:
                row["status"] = "ok"
                ok += 1
                continue
        good, code, dest = download(session, row["url"], stem, retries=retries)
        row["http_code"] = str(code)
        if good and dest and dest.stat().st_size > 512:
            row.update(
                status="ok",
                path=str(dest.relative_to(ROOT)),
                sha256=sha256_of(dest),
                bytes=str(dest.stat().st_size),
                fetched_at=time.strftime("%Y-%m-%dT%H:%M:%S"),
            )
            ok += 1
        else:
            row["status"] = "failed"
            failed += 1
            LOG.error("failed %s -> %s", row["doc_id"], row["url"])
        write_manifest(rows)
        time.sleep(rate + random.random() * 0.5)

    write_manifest(rows)
    LOG.info("done ok=%d failed=%d", ok, failed)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--rate", type=float, default=1.5)
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--retries", type=int, default=3)
    args = ap.parse_args()
    run(rate=args.rate, limit=args.limit, retries=args.retries)


if __name__ == "__main__":
    main()
