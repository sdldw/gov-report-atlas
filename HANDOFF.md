# 交接文档（HANDOFF）

> 写给接手的 AI 编码代理，也写给未来的自己。
> **先读完这一份再动代码。** 最后更新：2026-12-06

---

## 1. 这个项目是什么

分析「新质生产力」这一政策概念如何扩散到地方政府工作报告，以及进去之后发生了什么。

- 语料：各省级政府门户**公开发布**的政府工作报告
- 方法：句级共现、汉字分母、平衡面板、与中央报告逐句比对
- 结论（基于旧语料）：地方说法趋同、做法分化

仓库：https://github.com/sdldw/gov-report-atlas

---

## 2. 现在停在哪（**最关键，先看这段**）

语料正在从 **20 省 / 174 份** 扩到 **33 个省级单位 × 12 年（2015–2026）= 396 份**。
清单已经扩完了，但**下游一步都还没跑**。

```
探针        ✅ 完成
清单        ✅ 396 行（33 地区 × 12 年，完全矩形）
下载        ⚠️ 373 成功 / 23 失败
解析        ❌ data/interim/text/ 是空的
指标        ❌ data/processed/ 里还是 174 份时代的旧结果
图表        ❌ docs/figs/ 是 12-04 的旧图
报告        ❌ docs/report.md 与 README 全部数字基于 174 份
```

**测试现在有一条红的**，这是预期内的：

```
tests/test_config.py::test_manifest_matches_declared_scope
  assert 396 == 174   # manifest drifted from declared scope
```

原因：`config/regions.yaml` 的 `scope` 还写着 `provinces: 20 / documents: 174`。

---

## 3. 环境与常用命令

```bash
# Python 3.13，已建好虚拟环境
.venv/Scripts/python.exe -m pytest -q          # 测试（离线，很快）
.venv/Scripts/python.exe -m ruff check src tests scripts   # 静态检查
.venv/Scripts/python.exe scripts/xxx.py        # 跑脚本
```

Makefile 里有 `make test` / `make lint` / `make install`，但它用的是全局 `PY`，
**Windows 上要显式覆盖**：

```bash
make fetch PY=.venv/Scripts/python.exe      # = python -m gra.fetch --limit 0
make parse PY=.venv/Scripts/python.exe      # = python -m gra.parse
make attention PY=.venv/Scripts/python.exe  # = python -m gra.attention
```

没有 console scripts，全部走 `python -m gra.<module>` 或 `scripts/` 下的脚本。

---

## 4. 未提交的改动（全部属于扩样工作）

```
 M data/manifest.csv      +570 / -188        ← 扩到 396 行
 M src/gra/fetch.py       +106                ← TRS 分页抓取
 M src/gra/parse.py       +52                 ← 繁→简 + 去页面杂项
?? scripts/expand_manifest.py   12 KB        ← 扩样主脚本（新）
?? data/probe/probe_official.py  1.7 KB      ← 临时探针（新，最后一次编辑 12-06 17:56）
?? data/probe/search_missing.py  2.1 KB      ← 搜索引擎找缺失报告（新）
?? data/probe/search_edge.py     1.1 KB      ← 同上，另一条路（新）
?? data/probe/recovery_urls.json 1.5 KB      ← 补抓到的可用 URL（新）
?? data/probe/ce_fallback.csv                ← ce.cn 归档兜底表（新）
```

### 三个改动的技术要点

**`fetch.py`：多页文章**
门户用 TRS CMS，长文分页标记是
`createPageHTML(N, 0, "name", "ext")`。
现在会自动跟到 `name_1.ext … name_N.ext`，各页之间用
`<!-- GRA_PAGE_BREAK -->` 拼接。

**`parse.py`：繁体转换 + 去杂项**
- 香港/澳门的报告是繁体，`normalize_script()` 用 `zhconv` 转简体
- 判断阈值：繁体标记字累计 ≥ 20 才转，避免误伤
- `_strip_chrome()` 去 script/style/nav/header/footer
- **特殊处理**：ce.cn 把正文整个包在 `<form id="formarticle">` 里，
  不能无脑删 form，只删没有 `TRS_Editor` / `articleText` / `zoom` 的

---

## 5. 待办（按顺序做，每步都有验证方法）

### 第 0 步：先存档

```bash
git add -A && git commit -m "wip: expand corpus to 33x12=396 (unverified)"
```

现在这堆改动**一点都没提交**，先落盘再动手。也可以开个 `wip/expand` 分支。

### 第 1 步：补齐 23 份失败的报告

按地区分布：

| 地区 | 缺失份数 | 年份 |
|---|---|---|
| 重庆 | 5 | 2018–2022 |
| 天津 | 4 | 2015–2020 |
| 青海 | 4 | 2016–2019 |
| 江西 | 2 | 2018–2019 |
| 海南 | 2 | 2015–2017 |
| 陕西 | 2 | 2020–2021 |
| 福建 / 广东 / 甘肃 / 新疆 | 各 1 | 2015–2018 |

**已探过的线索**（见 `data/probe/probe_official.py`）：
青海、江西、甘肃的门户要么 SSL 老旧（已加 `LegacySSLAdapter` 兼容），
要么栏目页是动态渲染取不到文章路径。

**建议的兜底顺序**：
1. `data/probe/ce_fallback.csv`——中国经济网年度归档（`district.ce.cn/zt/{year}/zfgzbg/`）
2. `data/probe/recovery_urls.json`——已经找到的可用替代 URL
3. 搜索引擎定向找（`search_missing.py` 的思路）
4. 实在拿不到 → 在 `regions.yaml` 的 `excluded` 里写明原因，**不要留占位行**

验证方法：`data/manifest.csv` 里 `status=ok` 的行数达到 396。

### 第 2 步：更新声明的规模

改 `config/regions.yaml`：

```yaml
scope:
  provinces: 33            # 20 → 33
  documents: 396           # 174 → 396
  balanced_panel: "33 省 × 12 年 = 396 份"   # 原来是 10 省 × 12 年
```

**注意**：原报告的方法论里有一条「各年省份数不同，所以只用 12 年齐全的 10 省」。
现在 396 是**完全平衡面板**，这条论述要重写——不是删掉，而是改成
「扩样后语料已完全平衡，此前的子样本限制不再需要」。

改完 `pytest` 应该变绿。

### 第 3 步：重跑下游全链路

```bash
make fetch PY=.venv/Scripts/python.exe      # 抓取（--limit 0 表示全量）
make parse PY=.venv/Scripts/python.exe      # 解析到 data/interim/text/
make attention PY=.venv/Scripts/python.exe  # 注意力指标
```

**每跑完一步检查产物**：`data/interim/text/` 应该有 ~396 个 txt。

### 第 4 步：重算指标与图表

```bash
.venv/Scripts/python.exe scripts/copyrate.py
.venv/Scripts/python.exe scripts/translation.py
.venv/Scripts/python.exe scripts/robustness.py
.venv/Scripts/python.exe scripts/figures.py
```

### 第 5 步：更新所有对外数字

README 和 `docs/report.md` 里**每一个数字都基于 174 份**，全部要重算：

- 总字符数、汉字数、句子数
- 覆盖率（88% / 94%）
- 提及强度（1.62 → 3.82 → 4.39）
- 绑定比例、「双碳」注意力从 0.326 掉到 0.083
- 整句复制率 0.2%、8 字片段重合率 13.6% → 25.9%

**扩到 396 后这些数字几乎肯定都会变。** 不要假设结论不变——
如果结论变了，以新数据为准，并把变化写进 `docs/process.md`。

---

## 6. 必须知道的坑

1. **`.venv` 里装了 `zhconv`，但 `pyproject.toml` 没声明它。**
   `parse.py` 用 `try: import zhconv / except ImportError: return text` 兜底，
   所以**新环境装依赖后会静默不转繁体**，香港/澳门的文本会带着繁体进分析。
   → 记得把 `zhconv` 加进 `dependencies`。

2. **`data/raw/` 和 `data/interim/` 不进 git**（见 `.gitignore`）。
   备份/迁移时必须单独处理这两个目录，否则语料全丢。

3. **仓库体积 817 MB，但 git 只追踪 61 个文件（.git 才 1.2 MB）**。
   大部分体积在 `data/raw`（158 MB）和 `data/interim`（36 MB）。

4. **门户站点很脆**：老站有 SSL 兼容问题、动态渲染、URL 失效。
   抓取失败先看 `status` 和 `http_code` 两列，不要盲目重试。

5. **平衡面板那段论述和旧数字绑在一起**，改数字时容易漏掉正文里的那句话。

---

## 7. 接手后的第一条指令（可直接复制给代理）

```
先读仓库根目录的 HANDOFF.md，再读 README.md 和 config/regions.yaml。

然后做三件事，不要动代码：
1. 用三句话复述：这个项目在研究什么、现在语料是什么规模、卡在哪一步
2. 跑一次 .venv/Scripts/python.exe -m pytest -q，报告哪些测试红了
3. 给我一个"补齐 23 份缺失报告"的方案，按可行性排序

等我确认后再开始改。
```

---

## 8. 文件地图

| 路径 | 作用 |
|---|---|
| `config/regions.yaml` | 声明的语料范围（**当前与 manifest 不一致**） |
| `config/portals_seed.yaml` | 各省门户种子 |
| `config/concepts.yaml` | 概念词典（新质生产力等） |
| `data/manifest.csv` | 唯一的语料真源：doc_id → URL → SHA256 → status |
| `data/raw/` | 原始 HTML（不进 git） |
| `data/interim/text/` | 解析后的纯文本（**当前为空**） |
| `data/processed/` | 指标产物（**旧数据**） |
| `src/gra/` | 核心库：fetch / parse / attention / report |
| `scripts/` | 各阶段命令行入口 |
| `docs/report.md` | 分析报告正文 |
| `docs/process.md` | 过程记录（改动理由写这里） |
| `docs/qc.md` | 质检记录 |
