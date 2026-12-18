# 校验/异常码与修复

## 脚本返回码

| 脚本 | 返回码 | 说明 |
|---|---|---|
| `probe_env.py` | 0 | 总是成功；看 `env_report.json` |
| `discover.py` | 0 | 写 `case_context.json`；warnings 提示无材料/无图片/无参考文献 |
| `extract_materials.py` | 0 / 2 | 2 = 没抽到任何段落/表/文献 |
| `validate.py` | 0 / 2 | 2 = 有 fail；stdout 列出 `Vxx` 与细节 |
| `assemble.py` | 0 / 2 | 2 = `status=failed`（仍会写产物便于检查） |
| `selfcheck.py` | 0 / 2 | 2 = 合成案例或负例断言失败 |

## `validate.py` 检查项

| id | 失败原因 | 修复 |
|---|---|---|
| V01_draft | 无 `work/draft.json`、无 sections 或格式错误 | 按 `reference/draft_schema.md` 写 draft |
| V02_case_id | draft.case_id ≠ 输入 | 改成 `case_context.json` 的 case_id |
| V03_title_placeholders | 标题 <8 字符；任意段落含 TODO/TBD/lorem/[citation needed] | 补标题；删占位符 |
| V04_required_sections | 缺必需章节（按 heading 别名匹配） | 补章节；检查 heading 是否用了可识别别名；References 由 assembly 生成（材料无 refs 时需在 draft 写 References 节或接受失败） |
| V05_section_order | Results 在 Methods 前 / Discussion 在 Results 前 / Conclusion 在 Results 前 / Introduction 在 Methods 后 | 调整 `sections` 顺序 |
| V06_paragraph_evidence | 正文某段 `evidence` 为空 | 为该段补 M/T/F/R/IMG/S/图注/逐字引文；声明缺失写 gap 说明 |
| V07_evidence_ids | evidence 是未知 id（如 M999）/引文不在材料中 | 用 `materials.json` 的真实 id；逐字引文 ≥12 字符且完全一致 |
| V08_claims | claim.text 不是段落逐字子串；claim 无 evidence；claim 引用未知；claim 不是对象 | 从段落原文复制 claim 子串；补 evidence；citations 用 R# |
| V09_citations | `[@R#]` 不在登记表；段落 citations 列表未知；正文出现登记表外 DOI | 用 `references.json` 的 R#/key；删新 DOI；没有文献就不引 |
| V10_reference_registry | 用了引用但材料无任何参考文献 | 不在正文引用；或把参考文献材料补进输入重跑 |
| V11_numbers | 段落/图注出现材料没有的数字（或引用了不存在的 Fig/Table 编号） | 改成材料里的数字；删派生数；没有的数字不写；图/表号先声明 |
| V11b_allow_numbers（warn） | 用了 `meta.allow_numbers` | 尽量去掉；确需使用写清理由 |
| V12_figures_tables | 图/表 label 格式错、caption 过短、source 缺失/不可解析、from_table 不存在、表格单元数字不在材料、正文提到未声明 Fig/Table | 修 label/caption/source；用真实 T#/M#；补声明或删正文引用 |
| V12b_visual_coverage（warn） | 材料有图表但 draft 未声明 | 加 figures/tables（真实 caption/source） |
| V13_consistency | 摘要数字不在 Methods/Results，或结论数字不在 Results/Abstract | 让数字一致；不写新数字 |
| V14_word_limit | 正文/摘要超限，或明显低于下限（warn） | 压缩/补充（不编内容）；确认 limits 来自 case_context |
| V15_gaps | gap 条目缺 item/reason；声明段说 not reported 但 gaps 为空；声明段占位符 | 在 `draft.gaps` 登记；删占位符 |
| V16_language（warn） | 语言与 case_context.language 不符 | 用目标语言写；确认 case.json 的 language |
| V17_abstract（warn） | 没有 Abstract 节 | 补摘要（若体裁需要） |

## 异常码（`exceptions.json`）

| code | 触发 | 处置 |
|---|---|---|
| `DISCOVERY_WARNING` | 无材料/无图片/无参考文献 | 检查输入；缺图/缺文献按说明处理 |
| `MATERIAL_WARNING` | 某材料抽取为空/失败 | 检查文件/PDF 路线；必要时 OCR 后重跑 |
| `FIGURE_IMAGE_UNAVAILABLE` | figure 无 image/from_figure 且材料无匹配图 | 有真实图片则用 from_figure/image；否则 caption-only，status 可能 partial |
| `GAPS_DECLARED`（info） | `draft.gaps` 非空 | 作者确认项；正常，不影响 status（除非其它 warn） |
| `DOCX_NOT_RENDERED`（info） | 无 python-docx 或渲染失败 | manuscript.md 仍为可编辑交付；安装 python-docx 后重跑 |
| `NO_REFERENCE_REGISTRY`（warn） | 材料无参考文献 | 不引用外部文献；若需 References 节，材料里补参考文献 |
| `VISUALS_UNUSED`（warn） | 材料有图表但 draft 未用 | 补图表或确认体裁不需要 |
| `WORD_LIMIT_WARN` / `LANGUAGE_WARN` / `ALLOWED_NUMBER` / `ABSTRACT_MISSING` | 对应验证 warning | 按上表修 |
| `UNMAPPED_CONTRACT_FIELD` | output_contract 有未知键 | 在 `work/agent_meta.json` 写同名键后重跑 `assemble.py` |
| `ARTIFACT_MISSING` | 缺 manuscript.md | 重跑 assemble；检查 draft |

## 常见现象

- **参考文献没解析出来**：检查 `.bib` 格式/`references.json` 的 `by_key`；若参考列表在
  md/docx 里，确认每条是独立段落（`[n] ... 年份/DOI` 或 `Author (Year)...`）。解析失败时
  不引用外部文献；可在 `references.json` 手动补条目（保持 raw/字段）后重跑 validate/assemble。
- **BibTeX 的期刊字段没显示**：解析 `journal`/`booktitle` → `venue`；若仍缺，检查条目花括号
  是否闭合（脚本按平衡花括号提取）。
- **引用渲染成 `[1]` 但想用作者-年份**：`case.json`/`case_context.json` 设
  `citation_style="author_year"`（或 materials 指令含 APA/Harvard），重跑 assemble。
- **正文有 `Fig. 1` 但 validate 说没声明**：在 `draft.figures` 加 `{"label":"Fig. 1", ...}`；
  图号与材料图注/文件名一致；没有真实图就只写 caption+source。
- **数值差 0.11 被拒**：材料没有 0.11 时不能写；改写为两组值（0.82 vs 0.71）。
- **摘要写了 2024 被 V13 拒**：摘要里的数字必须也在 Methods/Results 出现（基金号 2024-118
  应只写在 Funding）。
- **声明段空 evidence 被 V06 拒**：若材料没有，文本必须含 "Not reported in the provided
  materials." 且 `gaps` 有对应条目；若材料有，给 evidence。
- **材料是扫描 PDF**：没有文字层 → 抽取为空/warning；用 OCR 转文字后作为新材料重跑；无法
  取得文字时如实失败/partial，不凭标题编内容。
- **字数不够下限**：不要加空话；可扩写方法与结果中的材料事实、限制与解释（仍须有 evidence）；
  确实不够时保留 warning/在 gaps 说明。
- **`manuscript.docx` 缺失**：`python3 -m pip install --quiet python-docx` 后重跑 assemble；
  没有 docx 时 manuscript.md 仍可编辑，exceptions 记 `DOCX_NOT_RENDERED`（info）。
- **输出契约有未知键**：在 `work/agent_meta.json` 写同名值，重跑 assemble；否则 null +
  `UNMAPPED_CONTRACT_FIELD` 并使 status 至少 partial。
