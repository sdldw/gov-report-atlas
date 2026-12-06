import re
import time
from urllib.parse import quote
import requests
from gra.parse import html_to_text

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
    ),
    "Accept-Language": "zh-CN,zh;q=0.9",
}

queries = [
    ("350000_2015", "2015年福建省政府工作报告 全文"),
    ("360000_2019", "2019年江西省政府工作报告 全文"),
    ("620000_2018", "2018年甘肃省政府工作报告 全文"),
    ("630000_2016", "2016年青海省政府工作报告 全文"),
    ("630000_2018", "2018年青海省政府工作报告 全文"),
    ("630000_2019", "2019年青海省政府工作报告 全文"),
]

# Also check mnw.cn 847430 and fujian statistical yearbook 2015
for u in [
    "http://www.mnw.cn/news/fj/847430.html",
    "https://tjj.fujian.gov.cn/tongjinianjian/dz2015/cn/html/a02.htm",
]:
    try:
        r = requests.get(u, headers=HEADERS, timeout=12)
        t = html_to_text(r.content)
        print("FJ test:", u, r.status_code, "len=", len(t), repr(t[:120]))
    except Exception as e:
        print("FJ test err:", u, e)

sess = requests.Session()
sess.headers.update(HEADERS)

for doc_id, q in queries:
    url = f"https://www.sogou.com/web?query={quote(q)}"
    try:
        r = sess.get(url, timeout=15)
        items = re.findall(r'<h3[^>]*>.*?href="([^"]+)"[^>]*>(.*?)</a>', r.text, re.S)
        print(f"\n=== {doc_id} (sogou len={len(r.text)}) ===")
        for href, ttl in items[:6]:
            ttl_clean = re.sub(r"<[^>]+>", "", ttl).strip()
            ttl_clean = re.sub(r"\s+", " ", ttl_clean)
            if href.startswith("/link?"):
                try:
                    rr = sess.get("https://www.sogou.com" + href, timeout=10, allow_redirects=True)
                    m = re.search(r'replace\("([^"]+)"\)', rr.text)
                    real_url = m.group(1) if m else rr.url
                except Exception:
                    real_url = href
            else:
                real_url = href
            print(" ", ttl_clean, "->", real_url)
    except Exception as e:
        print(doc_id, "ERR", e)
    time.sleep(0.8)
