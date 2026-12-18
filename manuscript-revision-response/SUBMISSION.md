# SUBMISSION — 审稿回复与论文修改（manuscript-revision-response）

## 好任务

**面向的场景**：收到审稿意见（或编辑意见摘要）＋指定版本基线稿件，要在**不改动其它内容**的前提下完成返修：
逐条拆解意见（含一条意见里的多个子要求）、把"已修改"真实落到稿件、给出每处修改在修改稿里的可核对定位
（段落/章节/行号/原文片段）、为补实验/补数据/补文献/重分析类意见建证据台账（能补的标明供给，不能补的
写清原因）、用合适语气写逐条回复信，并在多轮返修中维护"意见—修改—承诺"的版本台账。典型触发：
「逐条回复审稿人」「改稿 + response letter」「审稿意见拆解与修改定位」「多轮返修一致性」、
"point-by-point response to reviewers", "rebuttal letter", "revise the manuscript and respond".

**为什么值得做**：真实返修里意见多、要求交叉、改动分散，回复信必须逐条对得上；常见失败是只回"感谢"、
只答一半、说"已修改"但正文没改、说补了实验/数据却无证据、行号/位置指不到、返修时悄悄改了数字、语气
失当。本 Skill 把「拆解 → 结构化编辑（确定性落稿）→ 逐条回复与证据 → 门禁校验三者一致」做成可复跑流水线：
回复里的每个"已修改"都绑定并校验到修改稿中的真实锚点；数字/单位/引用有保真台账；证据状态机拒绝"无证据
的采纳"。

**明确不处理**：不运行实验、不做统计分析、不联网核实文献/仓库；不编造审稿人逐字原文、不冒称已补实验/已接收；
不替代作者对科学内容的判断。不预置答案，一切内容在运行时由 `/input` 材料生成。

## 好作品

- **入口 `SKILL.md`**：frontmatter `name`/`description`（中英触发词）；不变量、运行契约、Step 0–6 可执行
  工作流、三种 schema（edits / responses / evidence）、decision·tone·evidence 规则、异常处理、多轮台账、边界。
- **脚本分工**（仅 Python 3 标准库；docx/pdf 解析为可选依赖；全程无网络）：
  - `probe_env.py`：环境与 docx/PDF 提取器探测。
  - `read_case.py`：清点 `/input`（sha256）、自动识别基线稿件/意见文件、解析 `output_contract` 与语言线索。
  - `index_manuscript.py`：把基线解析为章节/段落/句子（稳定 `P001`/`P001-S1` id、行号、原始偏移），输出
    `baseline_outline.md`（供 agent 精确定位）与 `baseline_index.json`；子小节自动继承父章节（如
    Statistical analysis → methods）。
  - `parse_comments.py`：把意见文件拆成 `C1…` 条目与 `C1.1…` 原子子要求，识别审稿人分组、类型、严重度、
    行动动词、证据需求（实验/分析/数据/文献），输出 `comments.json` + `comments_flat.md` 草稿。
  - `apply_edits.py`：把 `edits.json` 解析成基线原始 span（`replace`/`replace_in_paragraph`/
    `rewrite_paragraph`/`delete_paragraph`/`insert_after_paragraph|before`/`insert_after_section`/
    `replace_section`/`append_section`），做唯一性/歧义/重叠检查，从后往前应用（未涉及文本逐字保留），
    重算修改稿索引并定位每个 edit 的 revised anchor，输出 `revised_manuscript.md`、`change_map.json/md`、
    `edit_results.json`。
  - `build_deliverables.py`：门禁 + 组装——覆盖校验、accepted 必须有已应用 edit、anchor 必须在修改稿中、
    证据规则（证据需求子要求需证据或充分说明）、数字/单位/引用保真台账（出现次数比较 + facts_exception）、
    生成 `response_letter.md`（摘要矩阵 + 逐条：意见原文/子要求/结论/语气/修改锚点/证据/局限/范围说明）、
    `evidence_checklist.md`、`preserved_facts.json`、`version_ledger.json`（多轮 + 上轮承诺追踪）、
    `changes.md`、`result.json`（`case_id` + 全部契约字段，支持 `--assign`）。
  - `selfcheck.py`：合成材料 25 项端到端自检。
- **可复用**：`reference/` 4 篇（edit_manifest、response_schema、comment_taxonomy、quality_checklist）、
  `templates/` 3 个、`examples/` 合成输入 + 纯文本示例输出（完整修订稿/回复信/定位/证据/台账/result）。
  无任何案例硬编码；换案例只重做 Step 1–4 的内容作者工作。
- **公开仓库**：`GITHUB_URL.txt` 指向 `Ficere/sci-manuscript-writing-skills` 的
  `manuscript-revision-response/` 目录（未登录可打开）。

## 好效果

**本地实际执行（合成自备样例，非平台隐藏案例）**：

```
PY=/Users/dp/.dsh/dsh-runtimes/dsh-primary-runtime/dependencies/python/bin/python3
$PY outputs/scripts/selfcheck.py --work work/selfcheck
→ RESULT: PASS (25/25 checks)
```

25 项覆盖：probe_env；read_case 正确识别稿件/意见/契约键；index 结构（11 段、含 abstract/introduction/
methods/results/discussion/references；子小节继承父章节）；parse_comments（2 位审稿人、5 条意见、11 个子要求、
2 个证据需求，id 稳定）；apply_edits（9/9 应用、0 失败、9/9 revised anchor 验证）；修改稿内容断言（因果措辞
已改、统计说明已补、新增 Ethics statement、新增 [3]、旧 Data availability 句已替换、旧 t 检验句已替换）；
build_deliverables PASS；`result.json` 含 `case_id` + 4 个契约字段且 `deliverable=revised_manuscript.md`、
`evidence_map=evidence_checklist.md`、`change_log=change_map.md`；全部交付物存在且非空；回复信覆盖 5 条意见与
11 个子要求、无 UNCOVERED、含范围说明与修改锚点；`preserved_facts` 14/14 数字保留、0 未解释缺失；
`version_ledger` 第 1 轮含 9 条 edit 锚点。**负例**：accepted 无 edit→`E_RESPONSE_NO_EDIT`；anchor 不在修改稿→
`E_RESPONSE_ANCHOR`；漏覆盖子要求→`E_COVERAGE`；证据需求子要求无可证实证据且无说明→`E_EVIDENCE_MISSING`；
find 不存在→`E_EDIT_NOT_FOUND`；find 歧义→`E_EDIT_AMBIGUOUS`。**事实保真**：把 Results 的 `1,240` 改为
`1,340` 且无 `facts_exception` → 门禁仍 PASS 但 `W_FACT_CHANGED` 警告且 `changed_undocumented=1`；补上
`facts_exception` 后 → 无警告且 `changed_documented=1` 并记录依据。**多轮**：用上一轮 ledger 运行 →
`rounds=2`、`prior_commitments=10` 且状态 `retained`。

**示例运行**（`examples/synthetic_case/input`）：9 条编辑把 11 个基线段落改为 14 段，`FINALIZE PASS`
（0 errors / 0 warnings），产出 `revised_manuscript.md`、`response_letter.md`（11.9KB）、`change_map.json/md`、
`edit_results.json`、`edit_manifest.json`、`comments_parsed.json`、`responses.json`、`evidence.json`/
`evidence_checklist.md`、`preserved_facts.json`（14/14 保留）、`version_ledger.json`、`changes.md`、
`result.json`；示例输出只含文本，不含二进制。

**尚未验证 / 限制**：
- 未在平台固定隐藏案例上运行（只看到公开接口示例与契约），未做基础 Agent 对照打分；本报告不含平台分数。
- 未在目标 Docker 镜像实跑：本地 Python 3.12.14；docx/PDF 输入依赖 `python-docx`/`fitz`/`pdftotext`，本机
  docx 可用、无 PDF 提取器（`probe_env` 会报，SKILL 说明替代路径）。
- `parse_comments.py` 是正则启发式：对编号错乱、多问句、隐含要求可能漏拆/错拆；SKILL 要求人工核对并直接
  修改 `comments.json`，门禁以修改后的 `comments.json` 为准。
- 事实保真按"值+单位"出现次数做近似核对（同值不同语境、数值重排可能产生误报/漏报）；只能保证被
  `preserved_facts.json` 记录到的那部分 + 警告提示，最终以 `change_map` 的 before/after 与人工复核为准。
- 修改稿是 Markdown（可编辑、可 diff）；若隐藏案例要求 DOCX/PDF 交付，需要环境转换工具或把 Markdown 作为
  权威源并在说明中标注（未自动生成 docx）。
- 未连接真实投稿系统/不联网核实引文，占位条目（IRB 号、文献细节、仓库 DOI）必须在回复与证据中如实标注，
  不构成真实投稿材料。
