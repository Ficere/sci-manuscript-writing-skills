---
name: materials-grounded-paper-writing
description: 从给定的研究材料（实验记录、数据表、图、参考文献列表、方法/结果笔记）写出可编辑的学术论文初稿：先建材料索引/事实表/参考文献登记表，再按学科章节模板写 draft.json（每段带证据定位，每个论断可逐条回溯，每个数字必须来自材料，引用只用给定文献的 [@R#] 标记），由脚本渲染 manuscript.md / DOCX、生成引用与参考文献、渲染图表，并硬校验数字/引用/章节/图表/一致性，缺失信息显式列为 gaps；不编造数据、文献、DOI 或声明。Triggers: write a scientific paper from research materials, manuscript drafting, IMRaD, data-to-manuscript, fact-grounded writing, citation management, editable draft, 学术论文写作, 从材料写论文, 初稿生成, 事实一致, 引用核对.
---

# 从研究材料写论文：先建索引，再写证据句，最后机器核对

任务不是「让模型写一篇像论文的文章」，而是**只把材料里真实存在的事实写到纸上**：
数字、单位、样本量、误差、显著性、图注、作者/年份/期刊/DOI 全部可回指材料；每个章节/段落
有证据定位；每个引用来自给定参考文献表；材料没给的（样本量依据、伦理审批、基金号、局限）
要么明确标为 gap，要么不写。产出是可继续编辑的 Markdown（可选 DOCX）初稿 + 证据映射。

## 何时使用

- 输入是研究材料（实验记录/笔记、CSV/表格、图、方法/结果说明、参考文献 .bib/.ris/列表、
  期刊或章节要求），任务是写一篇论文初稿或指定章节（Abstract/Introduction/Methods/Results/
  Discussion/Conclusion/声明/参考文献）。
- 要求交付可编辑稿件、事实—来源映射、修改/生成记录，并标注材料缺口与人工确认项。
- 英译触发词见 frontmatter。**不适用**：没有材料、要求模型自行检索文献或补实验（会变成编造）；
  纯润色已有稿件（用结构诊断类 Skill）；只做文献综述检索（本 Skill 不联网）。

## 不变量（硬约束）

1. **事实只来自材料**：稿件里每个数字必须能在材料语料中找到（`facts.json` 数字集合）；
   不换算/取整出材料外的新数字（如把 0.82 和 0.71 的差写成 "0.11" 只有在材料明确给出 0.11 时
   才写）。方法/样本/结果数字与材料一致。
2. **引用只用给定文献**：draft 中用 `[@R1]` / `[@R1; @R2]` 标记（R# 来自 `references.json`；
   也接受 bib key，若它与 R# 对应）。引用键必须在登记表中；不得写登记表外的 DOI/文献/年份。
   最后统一渲染为数字（[1]）或作者-年份（(Smith, 2019)）——由 `case_context.citation_style`
   决定，参考文献表由 `assemble.py` 从登记表生成，不需要手写 References 节。
3. **每段有证据**：正文每段 `evidence` 非空，指向材料段落 `M#`、表格 `T#`、事实 `F#`、文献
   `R#`、图片 `IMG#`、来源 `S#`、真实图注（`Fig. N`/`Table N`）或材料中逐字引文（≥12 字符）。
   声明段（Data Availability/Funding/Conflicts/Author Contributions/Ethics/Acknowledgements）
   有材料依据就写证据；材料没有就写 "Not reported in the provided materials." 并在 `gaps` 里
   登记（不能编造基金号/伦理批号/利益冲突）。
4. **claims 逐字**：若给段落加 `claims`（推荐的细粒度映射），`claim.text` 必须是该段原文的
   逐字子串（≥6 字符），并带 evidence；有引用就写 `citations`（R#）。claims 是可选但能显著
   提高可核验性；不加时整段 `evidence` 仍必须存在。
5. **图/表有来源**：`figures` 必须有 `label`（`Fig. N`）、`caption`、`source`（evidence 列表）；
   有材料图片用 `from_figure: "IMG1"` 或 `image` 路径；没有图片只写图注（不生成假图，记
   `FIGURE_IMAGE_UNAVAILABLE`）。`tables` 必须有 `label`（`Table N`）、`caption`、`source`；
   用材料表格 `from_table: "T1"` 或直接 `rows`（每个数字也须在材料中）。正文提到 `Fig. N`/
   `Table N` 必须已在 draft 声明。
6. **章节齐全**：`case_context.required_sections`（如 Abstract, Introduction, Methods, Results,
   Discussion, Conclusion, Data Availability, Funding, Conflicts of Interest, Author
   Contributions, References）；缺一不可（References 由 assemble 渲染；若材料无参考文献且无引用，
   也需在 draft 中含 References 节或由案例决定）。核心章节顺序：Introduction → Methods →
   Results → Discussion → Conclusion，不可倒置。
7. **不说材料没有的话**：结论用关联性措辞（"was associated with"），不要从横断面/观察性材料
   写因果（"drives/causes"）；限制来自材料；不做外部事实补充。摘要/结论里的数字必须在
   Methods/Results 出现（一致性）。
8. **不改材料、不编造分数**：原稿由 `draft.json` 渲染；稿件之外不添加材料外的数据/文献。
   Skill 包只含文本（无 png/pdf/docx）；示例图片/生成物只在运行时 `work/`、`/app/output`。

## 运行契约（以 `/input`、`/app/output` 为准）

- Skill 挂载 `/skills/weekly-skill`；输入 `/input`：`case.json`（`case_id`、`output_contract`、
  可选 `language/word_limit/abstract_word_limit/required_sections/citation_style`）、`task.md`、
  `materials/`（md/txt/docx/pdf/csv/tsv/bib/ris/json/yaml/html 与图片）。工作目录 `/app/work`；
  输出 `/app/output`。
- 预算：**64 次模型请求、900 秒、每次回复 16384 tokens**；3 个固定隐藏案例独立运行。
  先写一个可校验的短初稿（Abstract+Results+关键声明）保存，再扩写；不要等完美才落盘。
- 输出根字段来自输入 `output_contract`。默认公开字段：`case_id, status, deliverable,
  preserved_facts, evidence_map, change_log, version_boundary`（常见还有 `references`,
  `gaps`, `sections`, `manuscript` 等；**以实际读取为准**）。`result.json` 必须含每个键 +
  `case_id`；未知键可在 `work/agent_meta.json` 补。
- 依赖：Python 3 标准库；可选 `python-docx`（DOCX 渲染）、`Pillow`、`PyMuPDF`/`pdftotext`/
  `pypdf`/`pdfplumber`（PDF 材料文字）。无这些库时仍可写 `manuscript.md`，DOCX/图片缺失会如实记录。
- 输出（`/app/output`）：`manuscript.md`（可编辑主稿）、`manuscript.docx`（若 python-docx
  可用）、`draft.json`、`manuscript.json`、`evidence_map.json`、`preserved_facts.json`、
  `gaps.json`/`gap_report.md`、`change_log.json`、`version_boundary.json`、
  `compliance_checks.json`、`exceptions.json`、`result.json`。
- 资源限制（Skill 包）：≤50 个 UTF-8 文本文件、单文件 ≤500KB、总计 ≤2MB、无符号链接。

## 命令约定

```bash
SKILL=/skills/weekly-skill; W=/app/work; O=/app/output; IN=/input
mkdir -p "$W" "$O"
PY=python3
```

### Step 0 — 环境探测 + 发现输入

```bash
$PY "$SKILL/scripts/probe_env.py" --work "$W"
$PY "$SKILL/scripts/discover.py" --input "$IN" --work "$W"
```

读 `env_report.json`（python-docx/Pillow/PDF 路线）与 `case_context.json`：`case_id`、
`language`、`genre`、`citation_style`、`word_limit`、`abstract_word_limit`、
`required_sections`、`materials`、`images`、`output_contract_fields`、`instruction`。
如果材料路径/类型不符（如 `.bib` 被当 other），在 `case_context.json` 修正后重跑 Step 1。

### Step 1 — 抽取材料：段落/事实/表/图/参考文献

```bash
$PY "$SKILL/scripts/extract_materials.py" --input "$IN" --work "$W"
```

产物：`materials.json`（材料段落 `M1..`、表格 `T1..`（列/行）、图 `IMG1..` 与图注 cap）、
`facts.json`（`F1..` 每个数字+上下文+来源定位）、`references.json`（`R1..` + key +
authors/year/title/venue/doi，支持 BibTeX/RIS/文本参考条目/JSON）、`corpus.txt`。
**通读材料**（`work/materials.json` 或原始文件），列出：研究问题/假设、设计/样本/测量/分析、
每个结果数字（均值、差值、p、n、区间）、图/表、限制、声明信息、可用文献及其支撑的论断。
不要只看标题猜内容；`facts.json` 可帮你定位每个数字第一次出现的位置。

### Step 2 — 写 `$W/draft.json`（证据句级别的初稿）

完整 schema/示例见 `reference/draft_schema.md`。核心结构：

```json
{
  "case_id": "CASE-ID",
  "title": "明确、与材料一致的标题",
  "language": "en",
  "sections": [
    {"heading": "Abstract", "role": "abstract", "paragraphs": [
      {"text": "含数字与 [@R1] 标记的段落原文……",
       "evidence": ["M1", "M2", "T1", "R1"],
       "claims": [
         {"text": "段落中的逐字子串（≥6 字符）", "evidence": ["M2", "T1"], "citations": ["R1"],
          "numbers": ["0.82", "0.71"]}
       ],
       "citations": ["R1"]}
    ]},
    {"heading": "Introduction", "role": "introduction", "paragraphs": [ ... ]},
    {"heading": "Methods", "role": "methods", "paragraphs": [ ... ]},
    {"heading": "Results", "role": "results", "paragraphs": [ ... ]},
    {"heading": "Discussion", "role": "discussion", "paragraphs": [ ... ]},
    {"heading": "Conclusion", "role": "conclusion", "paragraphs": [ ... ]},
    {"heading": "Data Availability", "role": "data_availability", "paragraphs": [ ... ]},
    {"heading": "Funding", "role": "funding", "paragraphs": [ ... ]},
    {"heading": "Conflicts of Interest", "role": "conflicts", "paragraphs": [ ... ]},
    {"heading": "Author Contributions", "role": "author_contributions", "paragraphs": [ ... ]}
  ],
  "figures": [{"label": "Fig. 1", "caption": "……", "source": ["M6", "T1"],
               "from_figure": "IMG1"}],
  "tables": [{"label": "Table 1", "caption": "……", "source": ["T1"], "from_table": "T1"}],
  "gaps": [{"item": "Sample-size justification",
            "reason": "The provided materials do not report a power analysis.", "needs_author_input": true}]
}
```

**写作顺序（省时间）**：Results（先写最硬的数字/表）→ Methods（对应设计/测量/分析）→
Discussion（材料给出的解释与限制，用关联措辞）→ Introduction（研究问题 + 给定文献背景）→
Abstract（对已写数字的一致概括）→ Conclusion（不引入新数字）→ 声明（材料有就写，没有写
"Not reported in the provided materials." 并加入 `gaps`）→ figures/tables（真实图注/表格）。

**写得实**：每个数字出现前先在 `facts.json` 确认；`p = 0.003`、`n = 48`、`0.82`、`0.71`、
`0.11`、`8 weeks` 等必须来自材料；不要写材料没有的百分比、差值、区间或"显著"（除非材料
给了 p/CI）。`[@R1]` 中的引用只用于引入/讨论给定文献的论断，不能把本研究的结果"引用"给
外部文献。每个正文段落 `evidence` 至少一个 M/T/F/R/IMG/S 或逐字材料片段。

**引得对**：用 `[@R1]` 或 bib key（如 `[@smith2019]`，若登记表有该 key；由 `references.json`
的 `by_key` 决定；优先用 R#）。不确定某文献是否支持这句话时，改写成材料里明确说的内容或删去。
`citations` 列表与正文标记保持一致（至少 claims 里写清）。不写手动 References 节（assembly 生成）。

**全得起来**：按 `required_sections` 写齐章节（标题可为 `Materials and Methods` 等别名；验证
按角色匹配）；横断面/观察性材料不要用因果词（drives/causes/proves），用 "was associated with" /
"may"；结论/摘要数字必须与 Methods/Results 一致；字数限制（`word_limit`/`abstract_word_limit`）
通过 `validate.py` 检查。

**改得动**：用清晰的 `## Heading` + 自然段；不要塞 HTML/表格到段落文本里；图/表用
draft.figures / draft.tables（assembly 渲染成 Markdown 图/表）；`manuscript.md` 可直接编辑，
`manuscript.docx` 可选继续在 Word 修改。

### Step 3 — 自检（硬门禁）

```bash
$PY "$SKILL/scripts/validate.py" --work "$W"
```

`V01–V17` 检查：draft/case_id/title/占位符（TODO/TBD/lorem）、必需章节与核心顺序、每段
evidence、evidence id 可解析（M/T/F/R/IMG/S/图注/逐字引文）、claims 逐字+证据+引用、引用键
存在且无登记表外 DOI、**数字全部溯源**、图/表标签/图注/来源/正文引用一致、摘要/结论数字与
Methods/Results 一致、字数与摘要限制、gaps/声明、语言。失败给出 `Vxx` 与修法；修到 `fail=0`。

### Step 4 — 渲染与组装

```bash
$PY "$SKILL/scripts/assemble.py" --work "$W" --out "$O"
```

`assemble.py`：
- 把 `[@R#]` 渲染为数字引用（首次出现编号，References 按编号）或作者-年份引用（按作者排序），
  参考文献表从登记表生成（含 DOI）；把 `figures`/`tables` 渲染为 Markdown 图（复制真实图片到
  `output/figures/`）和真实表格，放在 Results 之后；渲染 `gaps` 节；写 `manuscript.md`；
  有 python-docx 时同时写 `manuscript.docx`。
- 写 `manuscript.json`、`draft.json`、`evidence_map.json`（每段 claims/evidence/数字→材料
  定位、引用、图表映射）、`preserved_facts.json`（用到的材料事实+引用+缺口）、`gaps.json`/
  `gap_report.md`、`change_log.json`、`version_boundary.json`、`compliance_checks.json`、
  `exceptions.json`、`result.json`（含全部 `output_contract` 字段 + case_id）。
- `status`：`fail>0 → failed`；warn/降级（如图片缺失、字数偏少、allow_numbers）→ `partial`；
  否则 `ok`。`gaps` 是信息性记录（不必然 partial）。

### Step 5 — 时间不够时的保底顺序

1. 先写 Results（核心数字/表）+ Methods + 一个摘要 + 必需声明（缺失写 gap），跑 validate/assemble；
2. 保证 `manuscript.md` + `result.json` + `evidence_map.json` 已存在且 `status` 诚实；
3. 再补 Introduction/Discussion/Conclusion、claims、图表、字数与完善 evidence。
   不要为了凑字数添加材料外句子。

## 常见异常与处置

| 现象 | 处置 |
|---|---|
| 材料没有参考文献/没有 .bib | `references.json` 为空：不引用外部文献；在 Introduction/Discussion 只写材料内容；不编 DOI。若必须写 References 节，由 assemble 输出空/说明或按案例处理 |
| 材料缺某声明（基金/伦理/利益冲突） | 写 "Not reported in the provided materials." 并在 `gaps` 登记，**不要**编造编号/批号 |
| 材料没有图/图片缺失 | `figures` 可只写 caption + source（不生成假图），记 `FIGURE_IMAGE_UNAVAILABLE`；有材料图片用 `from_figure`/`image` |
| 数字在材料里以另一种单位出现 | 只用材料原值/原单位；需换算时确保换算值也在材料中出现，否则不写；不能写"约 X" |
| 材料有 `0.82` 与 `0.71`，想写差 `0.11` | 只有材料明确给出 `0.11` 才写；否则写 "0.82 vs 0.71" |
| 论文要求 300 词摘要但材料有限 | 不编；在字数下限附近写实内容；若确实达不到下限，接受 V14 warning 并在 `gaps`/`exceptions` 说明 |
| `Fig. N`/`Table N` 在正文出现但 draft 没声明 | 在 `figures`/`tables` 里声明并用真实 caption/source；否则删掉引用；不要引用不存在的图表 |
| 引用键不识别（bib key 不在 by_key） | 用 `references.json` 的 R#（如 `[@R1]`）；`by_key` 列出可用 bib key |
| 扫描 PDF 材料 | `extract_materials.py` 可能抽不到字；用 harness OCR/工具转文字后作为新材料放入输入重跑；抽不到就不要凭标题写 |
| 输出契约含未知键 | 在 `work/agent_meta.json` 放同名键并重跑 assemble；否则 null + `UNMAPPED_CONTRACT_FIELD` |
| 预算快到 | 保底初稿先落盘；后续再补章节/证据；不要留空 manuscript.md |

## 自检（不依赖隐藏案例）

```bash
python3 "$SKILL/scripts/selfcheck.py" --work work
```

在 `work/_selfcheck/` 合成材料（notes.md、data.csv、references.bib、figure1.png）与案例，
自动写好一份含 11 个章节/声明、3 条引用、1 图 1 表的 draft，真实运行
`discover → extract_materials → validate → assemble`，并做 12 个负例（编造数字、伪造引用、
缺章节、缺证据、未知证据 ID、摘要数字不一致、非逐字 claim、未知图、占位符、新 DOI、
伪造表格单元、claim 无证据）。期望 `RESULT: PASS (56/56 checks)`。合成案例只验证流水线与
门禁，不代表隐藏案例，也没有平台分数。

## 文件清单

| 路径 | 用途 |
|---|---|
| `scripts/probe_env.py` | 探测库/PDF 路线，写 `env_report.json` |
| `scripts/discover.py` | 发现 case/材料/图片/契约/章节要求 → `case_context.json` |
| `scripts/extract_materials.py` | 材料 → 段落/数字/表/图/参考文献/语料（`M/T/F/R/IMG`） |
| `scripts/validate.py` | 初稿硬门禁（数字/引用/证据/图表/一致性/字数） |
| `scripts/assemble.py` | 渲染 manuscript.md/docx、引用与参考文献、图表、证据映射、result |
| `scripts/selfcheck.py` | 合成材料 + 12 个负例自检 |
| `reference/input_contract.md` | 输入布局、契约字段同义词、材料引用方式 |
| `reference/draft_schema.md` | draft.json 全字段/示例 + 写作模板 |
| `reference/writing_playbook.md` | 四问（写得实/引得对/全得起来/改得动）与章节写法、常见编造陷阱 |
| `reference/quality_checklist.md` | rubric 映射与交付前检查表 |
| `reference/troubleshooting.md` | 校验/异常码与修复 |
| `examples/` | 合成材料与示例输出（仅文本；图像/Word 运行时生成） |

原则：**材料没写的不写；写了的一定查得到；查不到的标出来。**
