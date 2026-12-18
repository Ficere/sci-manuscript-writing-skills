# 质量检查清单（对照 rubric）

评分维度：实际效果 40（任务完成度 15、正确性 15、完整性 5、可核验性 5）、使用增益 25、
创新增益 15、可靠体验 10、生态贡献 10 + GitHub 公开链接 5。

## A. 实际效果 40

| 检查点 | 本 Skill 落点 | 自检证据 |
|---|---|---|
| 任务完成度：在给定材料/记录/图表/文献基础上产出结构完整、可进入修改的章节稿（不是提纲/建议/素材堆） | Agent 写 `draft.json`（完整自然段、章节、图/表、声明、gaps）；`assemble.py` 渲染 `manuscript.md` + `manuscript.docx`；V04/V05 章节齐全 + 顺序；V03 非占位符 | 合成案例 11 个章节/声明、310 词正文、Abstract 68 词；56/56 checks |
| 正确性：数值、单位、样本量、统计显著性、图注、作者/年份/期刊/DOI 与材料/文献一致 | V11 所有数字必须在材料数字集合；V13 摘要/结论数字与 Methods/Results 一致；V09 引用键/DOI 必须在登记表；V12 表格单元值/图注数字必须来自材料；V08 claims 逐字；`facts.json` 定位每个数字 | 负例：编造 0.99、伪造引用 R99、新 DOI、伪造表单元 0.99、摘要 2024 不一致全部被拒 |
| 完整性：学科模板与任务要求的章节、图表、参考文献、声明字段齐备 | `case_context.required_sections`（case 字段或默认 IMRaD + 检测到的声明）；V04 缺章节 fail；V09 引用登记/References 自动生成；V15 gaps；V12 图表声明与正文引用一致 | 合成案例：Abstract/Intro/Methods/Results/Discussion/Conclusion/Data Availability/Funding/Conflicts/Author Contributions/References 全部渲染 |
| 可核验性：每条事实性论断能指回材料位置与文献条目；改动留痕 | 每段 `evidence`（M/T/F/R/IMG/S/图注/逐字引文）+ claims + `evidence_map.json`（逐段定位、数字→事实、引用使用位置、图表来源）+ `preserved_facts.json` + `change_log.json` + `version_boundary.json` | 每段证据映射、数字事实 9 条、3 条引用、图/表来源全部落盘；56 项断言 |

## B. 使用增益 25

- **质量增益**：从「模型凭记忆写」变为「材料索引→逐句证据→机器核对→渲染」；数字/引用/
  图表/章节/一致性/字数全部门禁；材料缺失显式 gap 而非编造。相对基础 Agent 常见的：数字
  抄错/取整、编造文献/DOI、缺章节/声明、摘要结果不一致、整段空话、图表无来源。
- **效率增益**：`discover → extract_materials → validate → assemble` 一条链；`extract_materials`
  自动处理 BibTeX/RIS/CSV/图注/参考条目；`facts.json` 直接定位数字出处；引用渲染/参考文献
  生成/图表排版/Word 渲染自动完成；`validate` 一次列出所有问题与修法，减少返工。
- **增益可验证性**：同材料、同章节模板、同字数/引用格式下，基础 Agent 与本 Skill 的稿件可用
  同一 `validate.py` 检查（V01–V17）；`evidence_map.json`/`preserved_facts.json` 让每条数字与
  引用可逐条复核；`change_log.json` 记录生成/未做事项。本地无隐藏案例分数，**不编造平台分数**。

## C. 创新增益 15

- **新增能力**：材料段落/表/图注/文献四类索引（M/T/F/R/IMG）；数字事实表与语料数字集合；
  段落级证据 + claims 逐字子串 + 引用登记表绑定；`[@R#]` 标记到数字/作者-年份渲染与自动
  参考文献；`from_table`/`from_figure` 真实图表渲染；摘要/结论/结果一致性检查；缺失声明转
  gaps；硬门禁（V01–V17）。
- **方法改进**：先抽取（数字/表/文献/图注）→ 再写（draft 证据化）→ 再机器核对（数字/引用/
  图表/一致性）→ 再做渲染（MD/DOCX/图/表/参考文献）→ 最后生成证据包（evidence_map/
  preserved_facts/gaps/change_log/version_boundary）。把「事实一致」从提示词要求变成可复算检查。
- **边界与价值**：不做联网检索/补实验/新分析（没有就 gap）；不是润色工具；不是排版系统；
  相对通用 LLM 写作的增量是「数字/引用/图表可溯源 + 缺失显式化 + 可复算门禁 + 可编辑产物与
  证据映射」；相对模板填充的增量是材料抽取、claims 映射、一致性检查与 gap 机制。

## D. 可靠体验 10

- 触发与易用：frontmatter 中英文触发词；Step 0–5 命令可直接复制；材料自动发现；`--work/--out`
  可改；错误/修法明确。
- 稳定性：只用标准库；无网络；draft 校验失败时仍可修正重跑；assemble 可从 draft + 材料确定性
  重渲染；重复运行无时间戳差异；缺失 docx/图片只记录异常不失败。
- 异常处理：无参考文献/缺声明/缺图/缺数据/字数不足/扫描 PDF/未知契约字段/引用键不识别/
  预算不足均有处置表；`exceptions.json` 与 `status` 如实反映。

## E. 生态贡献 10

- 文档：`SKILL.md` + `input_contract.md` + `draft_schema.md` + `writing_playbook.md` + 本清单
  + `troubleshooting.md`。
- 可复用：脚本可独立运行；`selfcheck.py` 合成材料 + 12 个负例回归 56 项；`draft.json` schema
  可被其他写作/审稿流水线复用；`examples/` 提供合成材料、draft 与示例输出（文本）。
- 分享：公开 GitHub 仓库（`GITHUB_URL.txt`）目录内即本作品；无二进制、无个人路径依赖。

## GitHub 公开链接 5 分

`GITHUB_URL.txt` 指向公开仓库目录；未登录 curl 200；目录内含 `SKILL.md` 与全部文本资源。

## 交付前检查表

- [ ] 已通读材料；不只看 `facts.json`/标题；引用的每个事实都能在材料中定位。
- [ ] 标题、`case_id` 正确；`required_sections` 全部存在（References 由 assembly 生成）。
- [ ] 核心章节顺序：Intro → Methods → Results → Discussion → Conclusion（无倒置）。
- [ ] 每个正文段落有 `evidence`；每个 evidence 是 M/T/F/R/IMG/S/图注/材料逐字引文。
- [ ] 可选 claims：`text` 是段落逐字子串；带 evidence；引用键存在。
- [ ] 每个数字都能在 `facts.json`/材料语料中找到；没有派生/取整/新百分比。
- [ ] 摘要/结论里的数字出现在 Methods/Results；`n` 一致。
- [ ] 引用只用 `[@R#]`/登记表内 bib key；没有新 DOI/新文献；没有手写 References 节。
- [ ] `figures`/`tables`：label/caption/source 齐全；正文提到 Fig/Table 都已声明；
      有真实图片用 `from_figure`/`image`；没有则只写图注并记异常。
- [ ] 声明段：材料有就写+证据；没有就写 "Not reported in the provided materials." 并在 `gaps` 登记。
- [ ] `gaps` 条目有 item/reason/needs_author_input；`gap_report.md` 生成。
- [ ] `validate.py` fail=0（warnings 可接受；字数不足/图片缺失会 partial 并记录）。
- [ ] `assemble.py` 后 `manuscript.md` 有标题/章节/渲染引用/References（含 DOI）/图/表/gaps。
- [ ] `result.json` 含 `output_contract` 全部键 + case_id；`status` 诚实（warn/降级 → partial）。
- [ ] 输出有 `manuscript.md`、`evidence_map.json`、`preserved_facts.json`、`change_log.json`、
      `version_boundary.json`、`gaps.json`、`compliance_checks.json`、`exceptions.json`、
      `result.json`（`manuscript.docx` 若 python-docx 可用）。
- [ ] Skill 包内无二进制（.md/.py/.json/.txt/.csv/.yaml/.yml/.svg）。
- [ ] 没有编造平台分数/对照分数；自检结果只报告本地合成案例。
