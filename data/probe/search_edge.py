import re
import subprocess
from urllib.parse import quote

EDGE = r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"

queries = [
    ("360000_2019", "2019年江西省政府工作报告 全文"),
    ("620000_2018", "2018年甘肃省政府工作报告 全文"),
    ("630000_2016", "2016年青海省政府工作报告 全文"),
    ("630000_2018", "2018年青海省政府工作报告 全文"),
    ("630000_2019", "2019年青海省政府工作报告 全文"),
]

for doc_id, q in queries:
    url = f"https://www.sogou.com/web?query={quote(q)}"
    res = subprocess.run(
        [EDGE, "--headless", "--disable-gpu", "--disable-blink-features=AutomationControlled", "--dump-dom", url],
        capture_output=True, text=True, encoding="utf-8", errors="ignore", timeout=25
    )
    html = res.stdout
    items = re.findall(r'<h3[^>]*>.*?href="([^"]+)"[^>]*>(.*?)</a>', html, re.S)
    print(f"=== {doc_id} (dom={len(html)}, items={len(items)}) ===")
    for href, ttl in items[:5]:
        ttl_clean = re.sub(r"<[^>]+>", "", ttl).strip()
        ttl_clean = re.sub(r"\s+", " ", ttl_clean)
        print(" ", ttl_clean, "->", href)
