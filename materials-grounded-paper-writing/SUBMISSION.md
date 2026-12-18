# 提交说明 — 从研究材料写论文（materials-grounded-paper-writing）

GitHub：https://github.com/Ficere/sci-manuscript-writing-skills/tree/main/materials-grounded-paper-writing

## 好任务：为什么值得做

把分散的实验记录、数据表、图、参考文献列表和笔记写成一篇可投稿的论文初稿，是科研中高频且
高风险的环节。现有 AI 写作的失败集中在四类：**写得虚**（数字抄错/按印象取整、样本量前后
不一致、把相关写成因果、补出材料没有的机制或百分比）、**引得错**（编造文献/DOI、引用不支撑
所在论断、格式混乱）、**不全**（漏章节/声明/图表/参考文献，缺失处不说明而用模糊话蒙混）、
**改不动**（整段堆砌、图注编号与正文对不上，作者无法逐条核对）。这些错误一旦进投稿就造成
返修甚至撤稿风险。

这道题要求交付一个 Agent 可调用的 Skill，在 3 个固定隐藏案例上真正产出一份**结构完整、
可编辑、事实与来源一致**的章节稿，并显式标注材料缺口与人工确认项：
**写得实**（数值/单位/样本量/图注/结论来自材料与真实文献）、**引得对**（每条引用真正支撑
论断，作者/年份/期刊/DOI 可查）、**全得起来**（学科模板与要求的章节、图表、参考文献、声明
字段齐备，缺失显式标注）、**改得动**（保留章节层级、图注编号与引用格式，可直接在 Word/MD
中继续修改并逐条复核）。

## 好作品：Skill 怎么用

**输入**：`/input/case.json`（`case_id` + `output_contract` + 可选语言/字数/章节/引用风格）、
`task.md`、`materials/`（md/txt/docx/pdf/csv/tsv/bib/ris/json/yaml/html + 图片）。
**输出**（`/app/output`）：`manuscript.md`（可编辑主稿）、`manuscript.docx`（若 python-docx
可用）、`draft.json`、`manuscript.json`、`evidence_map.json`、`preserved_facts.json`、
`gaps.json`/`gap_report.md`、`change_log.json`、`version_boundary.json`、
`compliance_checks.json`、`exceptions.json`、`result.json`（含全部 `output_contract` 字段 +
`case_id`）。

**关键流程**

```bash
SKILL=/skills/weekly-skill; W=/app/work; O=/app/output; IN=/input
python3 "$SKILL/scripts/probe_env.py" --work "$W"
python3 "$SKILL/scripts/discover.py" --input "$IN" --work "$W"            # case_id/契约/材料/章节/字数/引用风格
python3 "$SKILL/scripts/extract_materials.py" --input "$IN" --work "$W"   # 段落 M#/表 T#/数字 F#/文献 R#/图 IMG#
# 通读材料 → 写 work/draft.json（每段带 evidence，可选 claims；引用用 [@R#]）
python3 "$SKILL/scripts/validate.py" --work "$W"                          # V01–V17 硬门禁
python3 "$SKILL/scripts/assemble.py" --work "$W" --out "$O"               # 渲染 MD/DOCX/引用/图表 + 证据包 + result
```

**核心设计**

1. **材料索引先于写作**：`extract_materials.py` 解析 BibTeX/RIS/文本参考条目/JSON 为
   `R1..` 登记表（authors/year/title/venue/doi + key），CSV/TSV 为 `T1..` 表格，md/txt/docx/pdf
   为 `M1..` 段落；抽取每个数字的 `facts.json`（raw/norm/context/来源定位）、图 `IMG1..` 与
   图注；建 `corpus.txt`。BibTeX 字段（含 journal → venue）正确映射，图注/文件名与 Fig. N 对应。
2. **证据句级别的 draft**：Agent 写 `draft.json`——标题、`sections`（heading/role/paragraphs）、
   每段 `text` + `evidence`（M/T/F/R/IMG/S/真实图注/逐字材料片段）、可选 `claims`
   （逐字子串 + evidence + citations）、`figures`（label/caption/source/from_figure|image）、
   `tables`（label/caption/source/from_table|rows）、`gaps`（item/reason/needs_author_input）。
   正文引用只用 `[@R1]` / `[@R1; @R2]` 标记（也接受登记表内 bib key）；References 不手写。
3. **写得实/引得对/全得起来的硬门禁**（`validate.py` V01–V17）：
   - V11 每个数字必须在材料数字集合（facts+表+文献年份）；V13 摘要/结论数字必须与 Methods/
     Results 一致；V12 图/表 label/caption/source/from_table、表格单元数字、正文 Fig/Table 引用一致。
   - V09 每个引用键必须在登记表；正文出现登记表外 DOI → 拒绝；V10 引用了但没有参考文献表 → 拒绝。
   - V08 claims 逐字子串 + evidence + 引用存在；V06 每个正文段有证据；V07 evidence id 必须是
     真实 M/T/F/R/IMG/S/图注/材料逐字片段；V03 无 TODO/TBD/lorem/[citation needed]。
   - V04 必需章节齐全（按角色别名；References 由 assembly 生成）；V05 核心章节顺序；
     V14 字数/摘要限制；V15 声明缺失须写 "Not reported in the provided materials." 并进 gaps；
     V16 语言；V17 摘要。
4. **渲染与引用管理**：`assemble.py` 按首次出现编号（或作者-年份）渲染 `[@R#]`，从登记表生成
   带 DOI 的参考文献表；`from_table` 直接渲染材料表格、`from_figure`/`image` 复制真实图片到
   `output/figures/` 并嵌入；`gaps` 渲染为作者确认节；写 `manuscript.md` + 可选 `manuscript.docx`；
   生成 `evidence_map.json`（每段定位/claims/数字→事实/引用/图表/差距）、`preserved_facts.json`、
   `change_log.json`、`version_boundary.json`、`compliance_checks.json`、`exceptions.json`、
   `result.json`。
5. **缺失不编造**：材料没有的基金/伦理/利益冲突/样本量依据 → 写 "Not reported in the provided
   materials." + `gaps`；没有图 → 只写 caption+source 并记 `FIGURE_IMAGE_UNAVAILABLE`；没有
   参考文献 → 不引用外部文献；不写材料外数字/DOI/文献；异常与 `status` 如实（ok/partial/failed）。
6. **保底路径**：预算 64 请求/900 秒；先写 Results+Methods+摘要+声明并落盘，再补
   Introduction/Discussion/Conclusion、claims、图表与字数；不留空 manuscript.md。

**适用条件/边界**：有真实材料且要求从材料写稿；不联网检索/补实验/补分析；不做全文润色；
不做期刊排版；不生成/伪造图与数据；示例/自检仅为合成材料。详见 `SKILL.md` 与 `reference/`。

## 好效果：本地验证与对照证据

**验证方式**：`python3 outputs/scripts/selfcheck.py --work work` 合成材料（notes.md、data.csv、
references.bib、figure1.png）与案例（11 个必需章节/声明、字数 600/摘要 200、numeric 引用），
自动写好一份 310 词正文、68 词摘要、3 条引用、1 图 1 表的 draft，真实运行
`discover → extract_materials → validate → assemble`，并做 12 个负例。最终输出：

```
RESULT: PASS (56/56 checks)
```

**合成案例结果**
- `discover.py`：识别 case_id、citation_style=numeric、11 个必需章节、字数/摘要限制。
- `extract_materials.py`：15+ 材料段落（M#）、data.csv → Table `T1`、3 条 BibTeX → R1–R3
  （authors/title/venue/year/doi/key）、figure1.png 映射 `IMG1` + `Fig. 1` 图注、9 条数字事实。
- `validate.py`：16 项检查全 pass（0 fail/0 warn），正文 310 词、摘要 68 词；数字全部溯源；
  `[@R1]`–`[@R3]` 均登记；摘要/结论数字与 Methods/Results 一致；图表声明/引用一致。
- `assemble.py`：`manuscript.md` 渲染 11 个章节 + References（含 DOI）+ Fig. 1 真实图片
  （`figures/Fig_1.png`）+ Table 1 + Gaps 节；`manuscript.docx` 生成；`evidence_map.json`
  （逐段证据/claims/数字→事实/引用/图表）、`preserved_facts.json`（9 条数字事实）、
  `gaps.json`、`change_log.json`、`version_boundary.json`、`result.json`（10 个契约字段 +
  附加 summary/artifacts）；`status=ok`。

**12 个负例全部被拒**：编造数字 0.99（V11）、伪造引用 `[@R99]`（V09）、缺 Discussion 章节
（V04）、段落缺证据（V06）、未知证据 `M999`（V07）、摘要写材料里有但结果没有的 2024（V13）、
claim 非逐字（V08）、引用未声明 `Fig. 3`（V12）、占位符 TODO（V03）、新 DOI（V09）、
伪造表格单元 0.99（V12）、claim 无证据（V08）。

**与基础 Agent 的对照（设计口径，非平台分数）**
- 同一材料、同一章节模板/字数/引用格式下，基础 Agent 常见的「数字抄错/派生、编造文献/DOI、
  漏章节/声明、摘要与结果不一致、图表无来源、段落无证据」都会触发 V03/V04/V06/V08/V09/
  V11/V12/V13 等 hard fail；本 Skill 把这些质量要求前移到 validate，并产出逐段证据映射与
  数字/引用清单供作者复核。
- 每个数字/引用/图表都落到 `evidence_map.json`/`preserved_facts.json`；缺失项显式进 gaps 与
  gap_report；`manuscript.md`/`manuscript.docx` 可直接编辑；`change_log` 记录输出方式与未做事项。
- 本地**没有**平台隐藏案例分数，也未编造对照分数；56/56 是合成案例上的流水线与门禁自检。
  真实效果/增益由平台在 3 个固定案例 × 3 次重复上评定；本包交付可复跑流程、可复算校验与
  完整证据记录。

**本地可复现**
```bash
cd batch/harbor_sweep/challenge-308a6fdc
python3 outputs/scripts/selfcheck.py --work work   # 建议使用带 python-docx/Pillow 的 Python
```

**已知限制**
- 隐藏案例不可见；`case.json` 字段/输出契约键可能不同（`discover.py` 记 warnings；
  `assemble.py` 对未知键填 null + `UNMAPPED_CONTRACT_FIELD`，可在 `work/agent_meta.json` 补）。
- 材料抽取是启发式的：参考条目识别、图注/图片映射、表格解析可能漏/误；扫描 PDF 无 OCR；
  缺参考表时只能不引用，无法做外部文献检索。
- 事实检查限定在「数字/引用/图表/结构/声明」这些可机器核对的维度；**语义层面的科学正确性**
  （例如材料本身是否支持某机制解释）仍需作者审阅；claims 与 evidence 映射由 Agent 撰写，
  校验只保证其逐字/可解析/不新增事实，不替代专家判断。
- 字数不足下限、缺图片、allow_numbers 等情况会使 `status=partial` 并记录异常；不要据此声称
  已完成真实投稿版。
- `manuscript.docx` 需 python-docx；无该库时仅 `manuscript.md`（同样可编辑），不视为失败但
  记录 `DOCX_NOT_RENDERED`。
