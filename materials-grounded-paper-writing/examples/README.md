# Examples（合成示例，不是正式隐藏案例）

本目录只含文本文件（Skill 包不允许二进制）。合成图片与 DOCX 由 `selfcheck.py` 在 `work/` 生成。

## synthetic_case/ — 合成输入

- `case.json`：`case_id=SYN-WRITE-001`、`citation_style=numeric`、`word_limit=600`、
  `abstract_word_limit=200`、`required_sections`（11 个章节/声明）、`output_contract`
  （含 `references`、`gaps`、`sections` 等非默认键）。
- `task.md`：合成任务说明。
- `materials/notes.md`：虚构的睡眠—回忆随机交叉研究笔记（48 人、8 周、0.82 vs 0.71、
  p = 0.003、差值 0.11、限制、数据可用性、基金号 2024-118、利益冲突、作者贡献、Fig. 1 图注）。
- `materials/data.csv`：condition/mean/se 两行结果表 → `T1`。

`selfcheck.py` 另外在 work/ 生成 `materials/references.bib`（3 条 BibTeX：Smith 2019、Jones 2021、
Lee 2020，含 DOI → `R1–R3`）与 `materials/figures/figure1.png`（合成柱状图）。示例目录只保留
允许的文本文件，不包含 `.bib`（其扩展名不在平台允许的 Skill 文本资源白名单内）。

## example_output/ — 上述合成材料的演示输出

| 文件 | 说明 |
|---|---|
| `manuscript.md` | 渲染后的可编辑主稿：11 个章节/声明 + 数字引用 [1]–[3] + Fig. 1 嵌入 + Table 1 + Gaps 节 + References（含 DOI） |
| `manuscript.json` | 渲染后的结构化稿件（逐段 evidence/claims/数字→事实、引用、图表、gaps） |
| `draft.json` | 证据化初稿（Agent 撰写的结构化输入：每段 evidence/claims、`[@R#]` 标记、图表 source、gaps） |
| `evidence_map.json` | 逐段证据定位、数字→材料事实、引用使用位置、图表来源映射 |
| `preserved_facts.json` | 用到的 9 条材料数字事实及 locator、3 条引用、gaps、无外部来源声明 |
| `gaps.json` / `gap_report.md` | 样本量依据缺失（材料未报告 power analysis） |
| `change_log.json` | 从 draft 渲染的记录、引用风格、图表、未做事项 |
| `version_boundary.json` | 材料清单、引用风格、字数、作者确认项、未覆盖内容、局限 |
| `compliance_checks.json` / `exceptions.json` | validate 的 16 项检查（0 fail/0 warn）与异常记录（GAPS_DECLARED info） |
| `result.json` | 含全部契约字段 + case_id + 附加 summary/artifacts/deliverable_files |

本地复现：

```bash
python3 scripts/selfcheck.py --work work
# 期望：RESULT: PASS (56/56 checks)
# 产物：work/_selfcheck/output/manuscript.md 与 manuscript.docx（若 python-docx 可用）
```

示例中的 56/56 是合成材料上的流水线/门禁自检，不代表平台隐藏案例得分。示例中 `status=ok`
（无 warn；gaps 是 info 记录）。自检还运行 12 个负例（编造数字、伪造引用、缺章节、缺证据、
未知证据 ID、摘要数字不一致、非逐字 claim、未知图、占位符、新 DOI、伪造表格单元、
claim 无证据），全部应被 `validate.py` 拒绝。
