# 交接文档（HANDOFF）

> 写给接手的 AI 编码代理，也写给未来的自己。
> **先读完这一份再动代码。** 最后更新：2026-12-06

---

## 1. 这个项目是什么

分析「新质生产力」这一政策概念如何扩散到地方政府工作报告，以及进去之后发生了什么。

- 语料：各省级政府门户**公开发布**的政府工作报告
- 方法：句级共现、汉字分母、完全平衡面板、与中央报告逐句比对
- 结论：**说法被借用，但没有继续趋同；抓手在分化，而且越铺越深**

仓库：https://github.com/sdldw/gov-report-atlas

---

## 2. 现在的状态：主链路已跑通

```
探针        ✅
清单        ✅ 396 行（33 省级单位 × 12 年）
下载        ✅ 396/396 ok，SHA256 全部校验
解析        ✅ 396 个 json
主分析      ✅ 341 份（31 省 × 11 年，2015–2025，完全平衡）
指标        ✅ attention / translation / copyrate / robustness 全部重算
图表        ✅ 四张图已用新数据重画
文档        ✅ README、report.md、process.md 全部改写
测试        ✅ 19 passed
```

**没有未完成的技术债。** 唯一缺口是 2026 年数据（见第 5 节）。

---

## 3. 关键数字（写文档时以这些为准）

| 指标 | 数值 |
|---|---|
| 主分析样本 | 31 省 × 11 年 = 341 份，8,839,970 汉字，193,083 句 |
| 覆盖率 | 2024: 93.5%（29/31）；2025: 100%（31/31） |
| 平均提及次数 | 1.97 → 5.1（次/份） |
| 注意力份额 | 0.0761 → 0.2104（次/千汉字） |
| 转译：产业 | 70.5% → 58.6%（绝对 43 → 92 句） |
| 转译：机构 | 4.9% → **21.0%**（绝对 3 → **33 句**，11 倍） |
| 转译：平台 | 13.1% → 17.8%（绝对 8 → 28） |
| 任一具体工具 | 73.8% → 65.0%（**但绝对 45 → 102**） |
| 整句复制率 | 0.15% → 0.18% |
| 概念句 8 字重合 | **14.8% → 13.2%（不升反降）** |
| 全文 8 字重合（背景） | 4.45% → 5.22% |
| 双碳份额 | 0.3419(2022) → 0.1380(2024) → 0.0909(2025) |

⚠️ **两条最容易算错的口径**

1. **比例会骗人。** 2025 年含概念的句子从 61 涨到 157（2.6 倍），任何比例都被摊薄。
   判断"绑定变强还是变弱"必须同时看绝对句数。
2. **概念句重合率的分母是「含该概念的文档」**（2024 年 28 份、2025 年 31 份），
   不是全部 31 份。把 3 份无概念句的文档按 0 计入会虚低成 0.1333。

---

## 4. 环境与命令

```bash
.venv/Scripts/python.exe -m pytest -q          # 19 个用例，离线，0.1 秒
.venv/Scripts/python.exe -m ruff check src tests scripts
```

Makefile 用全局 `PY`，Windows 上要覆盖：

```bash
make fetch PY=.venv/Scripts/python.exe      # = python -m gra.fetch --limit 0
make parse PY=.venv/Scripts/python.exe      # = python -m gra.parse
make attention PY=.venv/Scripts/python.exe  # = python -m gra.attention
python scripts/translation.py
python scripts/copyrate.py
python scripts/figures.py
```

没有 console scripts，全部走 `python -m gra.<module>` 或 `scripts/` 下的脚本。

---

## 5. 唯一的缺口：2026 年（13 份存疑）

`manifest.csv` 的 `qa_flag` 列标了 13 份 2026 文档：

- **9 份 `suspect_source`**：取自部门网站或人民网的转载页，页面本身只发节选
  （内蒙古·退役军人事务厅、人民网江苏/江西/湖南、湖北·地方金融监管局、
  甘肃·政务服务网、青海某机构、以及两个市级站点）
- **4 份 `lossy_extract`**：原文完整但 `html_to_text` 丢了内容
  （河北 124 KB → 8,499 字、重庆 181 KB → 20,582 字、广西、福建）

**为什么没补**：中国经济网的年度归档（`district.ce.cn/zt/{year}/zfgzbg/`，此前各年都靠它补齐）
**2026 年是 404**——该年归档还没出。剩下只能逐省找官方原文，13 份都需要人工判断
（看标题是不是"全文"、比对同省上一年篇幅是否合理）。

**2026-12-06 的排查结论（下次从这里接着做）**

用项目自己的解析器验证了 6 个候选官方链接，结果分成三类，**说明"2026 短"不是单一原因**：

| 省 | 候选来源 | 解析出汉字 | 同省 2025 | 结论 |
|---|---|---|---|---|
| 内蒙古 | `xfj.nmg.gov.cn`（信访局） | 27,985 | 30,777（91%） | ✅ **换这个就修好了**（原转载页只有 13,964） |
| 江苏 | `tj.jiangsu.gov.cn`（统计局） | 13,955 | 30,103（46%） | ⚠️ 页面正文只有 14,035，**解析没丢，页面本身就短** |
| 湖北 | `www.hubei.gov.cn`（省门户） | 18,516 | 27,554（67%） | ⚠️ 同上，页面 18,769 |
| 青海 | `www.qhio.gov.cn`（新闻网） | 15,891 | 34,177（46%） | ⚠️ 偏短，待确认是否摘要版 |
| 江西 | `www.jiangxi.gov.cn`（省门户） | 16,556 | 31,453（53%） | ⚠️ 偏短 |
| 湖南 | `www.hunan.gov.cn` | — | 27,000 量级 | ❌ SSL 握手失败（`OP_LEGACY_SERVER_CONNECT` 也不够） |

**关键判断**：江苏、湖北的官方页正文只有 1.4–1.9 万字，而 `html_to_text` 的提取率是 99%——
**解析没有问题，是页面本身短**。这提示两种可能：

1. **2026 年报告确实更短**（2026 是「十五五」开局年，详细部署可能移到了规划纲要里）；
2. 或者这些页面是「摘要/要点版」，全文另有其页。

**在区分开这两者之前，不要轻易把 2026 放回主分析。** 区分的办法：找一份 2026 报告的
**PDF 原文**（公报版，通常是全文），比对字数是否与网页版一致。江西省人民政府公报
（`jiangxi.gov.cn/.../xWeTIP7u.pdf`）就是这样一个候选。

**另一类问题是解析丢内容**（`lossy_extract` 那 4 份：河北、重庆、广西、福建）：
原始 HTML 体积与前一年持平甚至更大，但解析结果腰斩。这是 `html_to_text` 的容器识别问题，
与 2026 的篇幅无关，修好它不会影响 2026 是否可信的判断。

**补齐后要做什么**：

1. 用新 URL 替换 manifest 对应行，`qa_flag` 清空；
2. 重新 `fetch` → `parse`；
3. **修 `html_to_text`**：现在的逻辑是"找到一个容器、拼够 300 字就返回"，
   页面结构一变就只拿到一部分。建议加一条兜底：若抽出的正文不足 `<body>` 全文的 60%
   且全文 > 3000 字，回退到 body 全文（去掉 script/style/nav/footer）；
4. 把 `config/regions.yaml` 的 `to:` 改回 2026、`documents:` 改成 372，同步改测试守卫；
5. 重跑 attention / translation / copyrate / figures，**重写文档里所有 2024–2025 的表述**。

⚠️ 第 5 步是关键：2026 一进来，覆盖率、强度、双碳那条曲线都会变，
**不要只加数据不改结论**。

---

## 6. 必须知道的坑

1. **`zhconv` 已加进 `pyproject.toml`**（曾经漏declared，导致繁简转换静默失效）。
2. **`data/raw/` 和 `data/interim/` 不进 git**（`.gitignore`）。备份/迁移必须单独处理，
   否则语料全丢。
3. **仓库体积 817 MB，git 只追踪 61 个文件（.git 1.2 MB）**，大头在 `data/raw`(158 MB)
   和 `data/interim`(36 MB)。
4. **ce.cn 把正文包在 `<form id="formarticle">` 里**，不能无脑删 form，只删没有
   `TRS_Editor` / `articleText` / `zoom` 的。
5. **TRS 分页**：长文切成 `name_1.ext … name_N.ext`，靠 `createPageHTML(N,0,name,ext)` 判断，
   `fetch.py` 已支持。但 2026 的文档里没有一份含该标记——说明 2026 的缺失不是分页问题。
6. **份额指标对小篇幅文档敏感**：江苏 2025 只 14,163 字，分母小会放大份额。
   跨省比较时同时参考绝对提及次数。

---

## 7. 接手后的第一条指令（可直接复制给代理）

```
先读仓库根目录的 HANDOFF.md，再读 README.md 和 docs/report.md。

然后做三件事，不要动代码：
1. 用三句话复述：项目在研究什么、当前样本规模、结论的核心主张
2. 跑 .venv/Scripts/python.exe -m pytest -q 和 scripts/verify_corpus.py，报告结果
3. 读 docs/process.md 第七节，说明扩样后哪两处结论发生了反转、为什么

等我确认后再动手。
```

---

## 8. 文件地图

| 路径 | 作用 |
|---|---|
| `config/regions.yaml` | 声明的语料范围（31 省 / 341 份 / 2015–2025） |
| `config/portals_seed.yaml` | 各省门户种子 |
| `config/concepts.yaml` | 概念词典 |
| `data/manifest.csv` | 唯一语料真源：doc_id → URL → SHA256 → status → **qa_flag** |
| `data/raw/` | 原始 HTML/PDF（不进 git） |
| `data/interim/text/` | 解析后的 json（396 个，不进 git） |
| `data/processed/` | panel / translation_sentence / copyrate 等指标表 |
| `src/gra/` | 核心库：fetch / parse / attention / **corpus（按 level 过滤样本）** |
| `scripts/` | 各阶段命令行入口 |
| `docs/report.md` | 分析报告正文（294 行） |
| `docs/process.md` | 过程记录，第七节是扩样全过程 |
| `docs/qc.md` | 质检记录 |
