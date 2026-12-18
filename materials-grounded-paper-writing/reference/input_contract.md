# 输入契约与输出字段

## 运行时布局（以实际读取为准）

```
/input/
  case.json              # case_id、task_instruction、output_contract；可选 language/genre/citation_style/
                         # word_limit/abstract_word_limit/required_sections
  task.md                # 通用题面
  materials/             # 研究材料（可多份）：实验记录/笔记 md/txt、docx、pdf、csv/tsv、json、yaml、
                         # .bib/.ris、html、图片 png/jpg/svg…
/app/work/               # 中间产物
/app/output/             # 最终交付
```

`discover.py` 递归扫描 `/input`（排除 `case.json`、`task.md`、`*workorder*`、`*rubric*`、`.py`、
`resources/`、`dataset(s)/`），把所有文本类文件作为材料，把图片单独登记到 `images`。
`extract_materials.py` 再按扩展名解析：

| 材料类型 | 解析结果 |
|---|---|
| `.bib` | BibTeX 条目 → `references.json`（R#、key、authors、title、year、venue、doi） |
| `.ris` | RIS 条目 → 同上 |
| `.md/.txt/.docx/.pdf/.html/.json/.yaml` | 段落 `M1..` + 自动识别参考条目（`[n] … 年份`、DOI 行、Author (Year) 行）→ 参考文献 |
| `.csv/.tsv` | 表格 `T1..`（columns/rows）；单元格数字进入 `facts.json` |
| `.png/.jpg/.../.svg` | 图片 `IMG1..`，若文件名含 `fig1`/`figure_2` 映射 label `Fig. 1/2`；图注段落（`Fig. N: …`）关联 |

`facts.json` 对每个段落与表格单元格抽取数字（raw/norm/context/来源定位/段落或表 id）；
`corpus.txt` 是全部段落+表格+参考文献 raw 的归一化文本，用于“数字溯源”和逐字证据校验。

## 自动归一化的案例设置（`case_context.json`）

| 键 | 来源 | 默认 |
|---|---|---|
| `case_id` | `case.json.case_id` | `unknown-case` |
| `language` | `case.json.language` 或材料/指令的中文字符判断 | `en` |
| `genre` | `genre`/`article_type`/`manuscript_type`/`paper_type` 或指令 | `original_article`（含 review/letter） |
| `citation_style` | `citation_style`/`reference_style`/`citation_format` 或指令 | `numeric`（出现 APA/Harvard/author-year → `author_year`） |
| `word_limit` | `word_limit`/`max_words`/... 或指令「不超过 N words」 | 无 |
| `abstract_word_limit` | `abstract_word_limit`/... 或指令「abstract … N words」 | 无 |
| `required_sections` | `required_sections`/`sections`/`must_cover` 或默认 IMRaD + 指令提到的声明（data availability/funding/conflicts/author contributions/ethics/acknowledgements） | Abstract, Introduction, Methods, Results, Discussion, Conclusion, References（+ 检测到的声明） |
| `materials` / `images` | 扫描结果 | — |
| `output_contract_fields` | `case.json.output_contract`（dict 键或 list） | 默认 7 字段 |

**章节别名**（验证按角色匹配，标题可用中英文别名）：
`abstract|summary|摘要` → abstract；`introduction|background|引言|前言|背景` → introduction；
`methods|materials and methods|methodology|方法|材料与方法` → methods；
`results|findings|结果` → results；`discussion|讨论` → discussion；`conclusion|conclusions|结论` →
conclusion；`references|bibliography|参考文献` → references；`data availability`/`funding`/
`conflicts of interest`/`author contributions`/`ethics`/`acknowledgements` → 对应声明角色；
`results and discussion` 同时计 results 与 discussion。

## 输出字段（`/app/output/result.json`）

默认公开字段：

| 字段 | 值 |
|---|---|
| `case_id` | 原样保留 |
| `status` | `ok` / `partial` / `failed` |
| `deliverable` | `manuscript.md`（可编辑主稿；`manuscript.docx` 若生成；`deliverable_files` 列全部） |
| `preserved_facts` | 不新增事实声明 + 用到的材料数字事实（value/context/locator/source）+ 引用 + gaps |
| `evidence_map` | 每段 text/render/evidence/claims/facts、引用映射、图/表映射、gaps |
| `change_log` | 从 draft 渲染的记录：章节、引用渲染、图/表、gaps、未做的事 |
| `version_boundary` | 材料清单、citation style、必需章节/字数、作者确认项、未覆盖内容、局限 |

**同义词映射**（`assemble.py`）：
`manuscript|draft|paper|target_artifact|output|primary_artifact|final_manuscript` → deliverable；
`source_map|claim_evidence_map|facts_map|sources|truth_map|evidence` → evidence_map；
`changes|revision_log|changes_made` → change_log；`version|version_record|confirmations` →
version_boundary；`gaps|missing|uncertainty|limitations|unresolved` → gaps 列表；
`citations|citation_map|reference_map` → 引用映射列表；`references|reference_list|bibliography` →
已用参考文献列表；`sections|section_map` → 章节表；`word_count|statistics` → stats。
其他键：先查 `work/agent_meta.json[key]`，否则 `null` + `UNMAPPED_CONTRACT_FIELD`。

`result.json` 始终额外包含：`deliverable_files`、`artifacts`、`summary`（标题、章节、字数、
引用/图表数、数字数、gaps、checks 计数）、`pipeline_version`。

## 交付物清单

| 文件 | 说明 |
|---|---|
| `manuscript.md` | 可编辑主稿（标题、章节、渲染后的引用、图/表、gaps、References） |
| `manuscript.docx` | 若 python-docx 可用；同一内容的 Word 版（可继续编辑） |
| `draft.json` / `manuscript.json` | 原始证据化初稿 / 渲染后的结构化稿件（含引用/图/表/统计） |
| `evidence_map.json` | 逐段证据、claims、数字→材料定位、引用和图表映射、gaps |
| `preserved_facts.json` | 用到的材料数字事实与引用、gaps、无外部来源声明 |
| `gaps.json` / `gap_report.md` | 材料缺口与作者确认项 |
| `change_log.json` | 生成/渲染记录（含未做的事） |
| `version_boundary.json` | 材料清单、风格、字数、作者确认、局限 |
| `compliance_checks.json` / `exceptions.json` | 校验结果与降级记录 |
| `result.json` | 全部 `output_contract` 字段 + `case_id` + 附加字段 |

**不要求**：检索新材料、补实验、编造缺失声明；材料没有的信息写 gap/说明而不是补造。
