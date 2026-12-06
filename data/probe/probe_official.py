import re
import ssl
import requests
from requests.adapters import HTTPAdapter

class LegacySSLAdapter(HTTPAdapter):
    def init_poolmanager(self, *args, **kwargs):
        ctx = ssl.create_default_context()
        ctx.options |= getattr(ssl, "OP_LEGACY_SERVER_CONNECT", 0x4)
        kwargs["ssl_context"] = ctx
        return super().init_poolmanager(*args, **kwargs)

s = requests.Session()
s.mount("https://", LegacySSLAdapter())
s.headers.update({
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/131.0.0.0 Safari/537.36"
})

# 1. Check qhrd.gov.cn for work report / 政府工作报告
r = s.get("http://www.qhrd.gov.cn/", timeout=15)
r.encoding = r.apparent_encoding or "utf-8"
print("qhrd title:", re.findall(r"<title>(.*?)</title>", r.text, re.S))
print("qhrd search/links:", re.findall(r'href=["\']([^"\']+)["\'][^>]*>[^<]*(?:工作报告|人代会|公报)[^<]*<', r.text)[:10])

# 2. Check jiangxi.gov.cn with LegacySSLAdapter
for u in ["https://www.jiangxi.gov.cn/col/col470/index.html", "https://www.jiangxi.gov.cn/"]:
    try:
        rj = s.get(u, timeout=15)
        rj.encoding = "utf-8"
        print("jx:", u, rj.status_code, len(rj.text), re.findall(r'href=["\']([^"\']*(?:gzbg|工作报告)[^"\']*)["\']', rj.text)[:5])
    except Exception as e:
        print("jx err:", u, e)

# 3. Check tjj.qinghai.gov.cn, tjj.gansu.gov.cn, tjj.jiangxi.gov.cn
for u in [
    "http://tjj.qinghai.gov.cn/",
    "http://tjj.gansu.gov.cn/",
    "http://tjj.jiangxi.gov.cn/",
    "http://www.qinghai.gov.cn/xxgk/gzbg/",
    "http://www.gansu.gov.cn/gszf/c100028/zfgzbg.shtml",
]:
    try:
        rt = s.get(u, timeout=10)
        print("probe:", u, rt.status_code, len(rt.text))
    except Exception as e:
        print("probe err:", u, e)
