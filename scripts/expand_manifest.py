"""Expand data/manifest.csv to full 33 provincial-level units (2015-2026) + central reports.

Sources (all public, official, verifiable):
  1. Preserved valid provincial-portal rows from existing data/manifest.csv
     (excluding known placeholder/index/wrong-report rows).
  2. Jilin official work report hub (http://www.jl.gov.cn/zcxx/gzbg/) for 2017-2026.
  3. China Economic Net annual local report archives
     (http://district.ce.cn/zt/{2015..2025}/zfgzbg/) covering all 31 mainland provinces.
  4. Verified 2026 official provincial/People's Daily URLs for the 14 missing 2026 reports.
  5. Hong Kong SAR Chief Executive's Policy Addresses (policyaddress.gov.hk, 2015-2026).
  6. Macau SAR Policy Addresses (gov.mo, 2015-2026).
  7. Central Government Work Reports (www.gov.cn, 2024-2026) -> data/raw/central/.

Also saves data/probe/ce_fallback.csv so any rotted legacy URL (<3000 chars or HTTP error)
can automatically fall back to its verified ce.cn archive URL.

Usage:
    python scripts/expand_manifest.py
"""
from __future__ import annotations

import csv
import re
from pathlib import Path
from urllib.parse import urljoin

import requests
import yaml
from lxml import html as LH

from gra.parse import decode

ROOT = Path(__file__).resolve().parents[1]
SEED = ROOT / "config" / "portals_seed.yaml"
MANIFEST = ROOT / "data" / "manifest.csv"
FALLBACK_OUT = ROOT / "data" / "probe" / "ce_fallback.csv"
CENTRAL_DIR = ROOT / "data" / "raw" / "central"

COLUMNS = [
    "doc_id", "code", "name", "level", "year", "kind",
    "url", "path", "sha256", "bytes", "status", "http_code", "fetched_at",
]

# Existing manifest rows known to be index/shell/wrong-document pages
BAD_EXISTING = {
    "150000_2026",
    "220000_2021", "220000_2022", "220000_2023", "220000_2024", "220000_2025",
    "330000_2019", "330000_2021", "330000_2022",
    "350000_2019",
    "520000_2015", "520000_2016", "520000_2017", "520000_2018", "520000_2019", "520000_2020",
}

# Verified 2026 full-text URLs for provinces missing/corrupted in original manifest
VERIFIED_2026 = {
    "130000": "https://www.hebei.gov.cn/columns/ab0652d2-7dc4-49e7-89f1-1901d3eb723b/202602/02/5ec76452-7af0-403a-b848-485c1e7577f3.html",
    "150000": "https://tyjrswt.nmg.gov.cn/sjwy/xwdt_sj/szyw_sj/202602/t20260212_2862551.html",
    "220000": "http://www.jl.gov.cn/zcxx/gzbg/202601/t20260130_3551040.html",
    "320000": "http://js.people.com.cn/n2/2026/0209/c360300-41497049.html",
    "330000": "https://www.hzlz.gov.cn/articles/28928.html",
    "340000": "https://www.laxf.gov.cn/ywsd/gcdt/8939124.html",
    "360000": "http://jx.people.com.cn/n2/2026/0209/c186330-41497802.html",
    "370000": "http://www.shandong.gov.cn/art/2026/2/1/art_97902_703515.html",
    "420000": "http://dfjrjgj.hubei.gov.cn/jrdt/202602/t20260205_5870701.shtml",
    "430000": "http://hn.people.com.cn/n2/2026/0224/c195194-41507400.html",
    "460000": "https://www.hainan.gov.cn/hainan/szfgzbg/202602/1e6254a0a84f4ca990bdcf37948c8496.shtml",
    "500000": "https://www.cq.gov.cn/zwgk/zfxxgkml/zfgzbg/202603/t20260326_15569494.html",
    "620000": "https://zwfw.gansu.gov.cn/gannan/tsfw/qyrzyqzq/zczx/zc/art/2026/art_6ba7a84a657a464a823616b381a3f50e.html",
    "630000": "https://www.qhass.org/html/cms/baodao/13752.html",
}

CENTRAL_URLS = {
    2024: "https://www.gov.cn/yaowen/liebiao/202403/content_6939153.htm",
    2025: "https://www.gov.cn/yaowen/liebiao/202503/content_7013163.htm",
    2026: "https://www.gov.cn/yaowen/liebiao/202603/content_7062625.htm",
}

SAR_UNITS = [
    ("810000", "香港特别行政区"),
    ("820000", "澳门特别行政区"),
]


def short_name(name: str) -> str:
    for suf in ("壮族自治区", "回族自治区", "维吾尔自治区", "自治区", "特别行政区", "省", "市"):
        if name.endswith(suf):
            return name[: -len(suf)]
    return name


def make_session() -> requests.Session:
    s = requests.Session()
    s.headers.update({
        "User-Agent": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
        ),
        "Accept-Language": "zh-CN,zh;q=0.9",
    })
    return s


def collect_ce_archive(session: requests.Session, provs: list[dict]) -> dict[tuple[str, int], str]:
    prov_map = {short_name(p["name"]): p["code"] for p in provs}
    found: dict[tuple[str, int], str] = {}
    for year in range(2015, 2026):
        url = f"http://district.ce.cn/zt/{year}/zfgzbg/"
        resp = session.get(url, timeout=15)
        resp.raise_for_status()
        doc = LH.fromstring(decode(resp.content))
        for anchor in doc.xpath("//a[@href]"):
            text = re.sub(r"\s+", "", "".join(anchor.itertext()))
            href = (anchor.get("href") or "").strip()
            if not href or href.startswith(("javascript:", "#")):
                continue
            absu = urljoin(url, href)
            if absu.rstrip("/") == url.rstrip("/"):
                continue
            if "roll" not in absu and "shtml" not in absu:
                continue
            for sname, code in prov_map.items():
                if text in (sname, next(p["name"] for p in provs if p["code"] == code)) or (
                    sname in text and "工作报告" in text
                ):
                    found.setdefault((code, year), absu)
    return found


def collect_jilin(session: requests.Session) -> dict[tuple[str, int], str]:
    url = "http://www.jl.gov.cn/zcxx/gzbg/"
    resp = session.get(url, timeout=15)
    resp.raise_for_status()
    doc = LH.fromstring(decode(resp.content))
    out: dict[tuple[str, int], str] = {}
    for anchor in doc.xpath("//a[@href]"):
        text = "".join(anchor.itertext()).strip()
        href = (anchor.get("href") or "").strip()
        m = re.search(r"(20\d{2})\s*年", text)
        if not m or "政府工作报告" not in text:
            continue
        year = int(m.group(1))
        if 2015 <= year <= 2026:
            out.setdefault(("220000", year), urljoin(resp.url, href))
    return out


def collect_hk(session: requests.Session) -> dict[tuple[str, int], str]:
    out: dict[tuple[str, int], str] = {}
    for year in range(2015, 2022):
        out[("810000", year)] = f"https://www.policyaddress.gov.hk/{year}/sim/pdf/PA{year}.pdf"
    for year in range(2022, 2027):
        out[("810000", year)] = f"https://www.policyaddress.gov.hk/{year}/public/pdf/policy/policy-full_tc.pdf"
    return out


def collect_macau(session: requests.Session) -> dict[tuple[str, int], str]:
    out: dict[tuple[str, int], str] = {}
    for year in range(2015, 2027):
        url = f"https://www.gov.mo/zh-hans/content/policy-address/year-{year}/"
        resp = session.get(url, timeout=15)
        resp.raise_for_status()
        doc = LH.fromstring(decode(resp.content))
        best = ""
        for anchor in doc.xpath("//a[@href]"):
            href = anchor.get("href") or ""
            if ".pdf" not in href.lower():
                continue
            text = " ".join("".join(anchor.itertext()).split())
            if f"{year}年" in text and ("施政报告文本" in text or "policy" in href.lower()):
                best = urljoin(resp.url, href)
                break
        if not best:
            for anchor in doc.xpath("//a[@href]"):
                href = anchor.get("href") or ""
                if ".pdf" in href.lower() and "policy" in href.lower() and "booklet" not in href.lower() and "review" not in href.lower():
                    best = urljoin(resp.url, href)
                    break
        if best:
            out[("820000", year)] = best
        else:
            print(f"[warn] Macau {year} PDF not found on {url}")
    return out


def fetch_central(session: requests.Session) -> None:
    CENTRAL_DIR.mkdir(parents=True, exist_ok=True)
    for year, url in sorted(CENTRAL_URLS.items()):
        dest = CENTRAL_DIR / f"central_{year}.html"
        if dest.exists() and dest.stat().st_size > 1000:
            print(f"central {year}: already exists ({dest.stat().st_size} bytes)")
            continue
        resp = session.get(url, timeout=20)
        resp.raise_for_status()
        dest.write_bytes(resp.content)
        print(f"central {year}: saved {dest.name} ({len(resp.content)} bytes)")


def main() -> None:
    seed = yaml.safe_load(SEED.read_text(encoding="utf-8"))["portals"]
    names = {p["code"]: p["name"] for p in seed}
    for code, name in SAR_UNITS:
        names[code] = name

    existing: dict[str, dict] = {}
    if MANIFEST.exists():
        with open(MANIFEST, encoding="utf-8") as fh:
            for row in csv.DictReader(fh):
                if row["doc_id"] not in BAD_EXISTING:
                    existing[row["doc_id"]] = row

    session = make_session()
    print("Fetching central reports...")
    fetch_central(session)

    print("Indexing ce.cn 2015-2025 archives...")
    ce_links = collect_ce_archive(session, seed)
    print(f"  ce.cn pairs={len(ce_links)}")

    print("Indexing Jilin official archive...")
    jl_links = collect_jilin(session)
    print(f"  jilin pairs={len(jl_links)}")

    print("Indexing HK & Macau Policy Addresses...")
    hk_links = collect_hk(session)
    mo_links = collect_macau(session)
    print(f"  hk={len(hk_links)} mo={len(mo_links)}")

    FALLBACK_OUT.parent.mkdir(parents=True, exist_ok=True)
    with open(FALLBACK_OUT, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=["doc_id", "code", "year", "url"])
        w.writeheader()
        for (code, year), url in sorted(ce_links.items()):
            w.writerow({"doc_id": f"{code}_{year}", "code": code, "year": year, "url": url})

    manifest_rows: list[dict] = []
    all_codes = [p["code"] for p in seed] + [c for c, _ in SAR_UNITS]

    for code in sorted(all_codes):
        name = names[code]
        for year in range(2015, 2027):
            doc_id = f"{code}_{year}"
            old = existing.get(doc_id)
            url = ""
            if old and old.get("url"):
                url = old["url"]
            elif (code, year) in jl_links:
                url = jl_links[(code, year)]
            elif year == 2026 and code in VERIFIED_2026:
                url = VERIFIED_2026[code]
            elif (code, year) in ce_links:
                url = ce_links[(code, year)]
            elif (code, year) in hk_links:
                url = hk_links[(code, year)]
            elif (code, year) in mo_links:
                url = mo_links[(code, year)]

            if not url:
                print(f"[MISSING] {doc_id} {name}")
                continue

            # Preserve on-disk file metadata only if file actually exists & matches url
            raw_path = (old or {}).get("path", "").replace("\\", "/")
            on_disk = (ROOT / raw_path).exists() if raw_path else False
            keep = bool(old and old.get("url") == url and on_disk)

            manifest_rows.append({
                "doc_id": doc_id,
                "code": code,
                "name": name,
                "level": "province",
                "year": str(year),
                "kind": "policy_address" if code in ("810000", "820000") else "work_report",
                "url": url,
                "path": raw_path if keep else "",
                "sha256": old.get("sha256", "") if keep else "",
                "bytes": old.get("bytes", "") if keep else "",
                "status": "ok" if keep else "pending",
                "http_code": old.get("http_code", "") if keep else "",
                "fetched_at": old.get("fetched_at", "") if keep else "",
            })

    with open(MANIFEST, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=COLUMNS)
        w.writeheader()
        w.writerows(manifest_rows)

    provs_covered = len({r["code"] for r in manifest_rows})
    print(f"\nManifest built: provinces={provs_covered}, documents={len(manifest_rows)}")


if __name__ == "__main__":
    main()
