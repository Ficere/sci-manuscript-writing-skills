---
name: manuscript-revision-response
description: 审稿回复与论文修改：把指定基线稿件 + 审稿意见清单变成可编辑修订稿、逐条回复信、修改定位、证据清单与版本台账；适用于“逐条回复审稿人 / point-by-point response / revise manuscript / rebuttal letter / 修改稿与回复信 / 意见拆解 / 多轮返修一致性 / evidence register”等场景。
---

# 审稿回复与论文修改：意见拆解 → 落稿修改 → 逐条回复 → 可核对定位

在**指定版本稿件**上完成返修：每条意见（及其多个子要求）都有明确处理结论；回复信里声称的每处修改都**真实
落在修改稿里**并能定位（段落 id / 章节 / 行号 / 原文锚点）；需要补实验/补数据/补文献/重做分析的意见，要么
有证据登记，要么写清为什么做不到；数字、单位、引用不凭空改变；多轮返修时上一轮承诺仍可追踪。

核心方法：**结构化编辑清单 `edits.json`（确定性应用）→ 修改稿 → `responses.json`/`evidence.json`（逐条回复
与证据）→ 门禁校验三者一致**。不靠"重写一遍全文"，也不靠"回复信里说已改"而正文没改。

## 何时使用

- 「帮我逐条回复审稿意见并修改稿件」「审稿人提了 N 条意见，改稿 + response letter」「返修：意见拆解、
  逐条回应、修改定位、证据补充、语气控制、版本一致」
- "revise the manuscript and write a point-by-point response to reviewers", "rebuttal letter",
  "address reviewer comments", "editor's comments", "multi-round revision ledger"
- 需要检查"回复信、修改稿、稿件版本三者对得上"的返修材料。

不要用本 Skill：
- 只写论文/文献综述不涉及审稿意见；只做统计建模/做实验（本 Skill 不运行湿实验，只如实登记证据状态）；
- 要求冒称已补实验、编辑已接收或真实审稿人逐字原文的请求（本 Skill 不编造）。

## 不变量（任何一步都不能破）

1. **只改指定基线**：修订只针对 `/input` 提供的基线稿件与意见清单；不引入第二份稿件/旧版本，不把"真实
   审稿人逐字意见、已补实验、编辑部已接收、整篇全文返修完成"写成事实。意见原文只从提供文件引用。
2. **逐条覆盖**：每个 comment 的每个 sub-requirement 都必须有 response；不得只回"感谢审稿人"或只答一半。
   一条意见里的多个子要求（(1)(2)(3)/(a)(b)/分号枚举）拆开分别回。
3. **改得准**：`accepted` / `partially_accepted` 的回复必须引用**实际应用成功**的 `edit_ids`；编辑找不到
   原文、有歧义或 anchor 在修改稿里定位不到 → 失败，不得口头声称已改。
4. **证得住**：需要补实验/补数据/补文献/重做分析的意见 → `evidence.json` 有对应条目（status =
   `provided` / `partial` / `planned` / `not_available`；非 provided 必须写 `cannot_do_reason`），或在
   response 的 `limitations` 里说清为什么做不到。不伪造数据、不伪造文献细节、不写"已补做"。
5. **对得上**：回复信里的修改位置由 `change_map.json` 的 revised locator（段落/章节/行/原文片段）生成；
   修改动作与 `revised_manuscript.md` 一致；`preserved_facts.json` 里基线数字/单位/引用不得静默变化
   （有意修改必须写 `facts_exception` 说明依据）。
6. **语气**：`tone` ∈ `accept / clarify / polite_disagree / appeal`；拒绝/澄清/申诉要给出理由（≥45 字符），
   不空话、不冒犯、不过度承诺。

## 运行契约

- 输入：`/input/case.json`（`case_id`、`task_instruction`、`output_contract`）、`/input/task.md`、
  `materials/` 下的**基线稿件**（`manuscript-baseline.md`，或 .txt/.docx/.pdf）与**审稿意见**
  （`reviewer-comments.md`，或 .md/.txt）。
- 工作目录：`/app/work`；输出：`/app/output`。
- 输出（全部文本）：
  - `revised_manuscript.md`（可编辑修订稿）、`response_letter.md`（逐条回复信草稿）
  - `change_map.json` / `change_map.md`（每条编辑的基线→修改稿定位；段落 diff）
  - `edit_results.json`、`edit_manifest.json`、`comments_parsed.json`、`responses.json`
  - `evidence.json` / `evidence_checklist.md`（证据台账）
  - `preserved_facts.json`（数字/单位/引用保真台账）
  - `changes.md`（修改日志 + 未决项 + 诚实边界）
  - `version_ledger.json`（基线/修改稿 hash、各轮编辑锚点、上一轮承诺追踪）
  - `result.json`：**必须**含 `case_id` + `output_contract` 每个字段（自动映射 + `--assign key=value` 覆盖）。
- Skill 目录：`/skills/weekly-skill`（下文 `$SKILL`）。脚本仅依赖 Python 3 标准库（可选 python-docx /
  PDF 文本提取器读 docx/pdf）；无网络。预算 64 请求 / 900 秒 / 每响应 16k tokens。
- 提交资源限制：≤50 UTF-8 文本文件、单文件 ≤500KB、合计 ≤2MB、无符号链接。

## 工作流（按顺序执行）

### Step 0 — 侦察（~5 秒）

```bash
SKILL=/skills/weekly-skill; W=/app/work; O=/app/output; mkdir -p "$W" "$O"
python3 "$SKILL/scripts/probe_env.py" --work "$W"
```

### Step 1 — 读题、清点输入

```bash
python3 "$SKILL/scripts/read_case.py" --input /input --work "$W"
```

- **完整读** `/input/task.md`、`/input/case.json`（尤其 `output_contract` 每个键）、基线稿件全文、意见文件全文。
- `$W/case_inventory.json`：`manuscript_path`、`comments_paths`、全部文件 hash、契约键与线索。
  若识别错了文件，用 `index_manuscript.py --manuscript <path>` / `parse_comments.py --files a,b` 显式指定。

### Step 2 — 基线索引 + 意见拆解

```bash
python3 "$SKILL/scripts/index_manuscript.py" --input /input --work "$W"
python3 "$SKILL/scripts/parse_comments.py" --input /input --work "$W"
```

- 读 `$W/baseline_outline.md`：每个段落有稳定 id（`P001`…）、行号（L…）、子标题、句子 id（`P001-S1`…）。
  这是编辑定位与回复锚点的共同坐标系。
- 读 `$W/comments.json` / `$W/comments_flat.md`：意见 `C1…` 与子要求 `C1.1…`；每条带 `type`
  （methodology/statistics/data/citation/clarity/writing/format/ethics/accuracy）、`severity`
  （major/minor）、子要求 `kind`（add_experiment/add_analysis/add_data/add_citation/clarify/correct/rewrite/
  format/statement/acknowledgement）与 `evidence_type`。
- **必须人工核对拆解**：正则只能做草稿。若漏拆/错拆，直接改 `$W/comments.json` 的
  `items[].sub_requirements`（保留 id 规则 `C<n>.<k>`，同步更新 `flattened` 可选——脚本以 `flattened`
  为准，但 `build_deliverables.py` 只用 `flattened` 做覆盖；最稳妥是改 `items` 后把 `flat` 重新生成：
  可手改 `flattened` 或写小脚本重建）。核对要点：一条意见里的多个要求是否拆开；是否把"感谢/评价"误当
  要求（可保留为 statement 以便回复致谢）；是否有被截断/缺失的意见（如实写进 notes/limitations）。
- 记下需要补实验/数据/文献/分析的意见（`evidence_needed: true`）——它们在 Step 4 必须有证据或说明。

### Step 3 — 写 `edits.json`，应用为修改稿

`$W/edits.json`（完整参考 `reference/edit_manifest.md`，模板 `templates/edits.template.json`）：

```json
{"edits": [
  {"id": "E01", "op": "replace", "find": "基线中逐字出现的原句", "replace": "修改后的句子",
   "comment_ids": ["C1"], "sub_requirement_ids": ["C1.1"], "reason": "为什么改", "evidence_ids": []},
  {"id": "E02", "op": "rewrite_paragraph", "target": "P005", "replace": "整段新文本",
   "comment_ids": ["C2"], "sub_requirement_ids": ["C2.1"], "reason": "..."},
  {"id": "E03", "op": "insert_after_section", "section": "methods", "heading": "Ethics statement",
   "replace": "新增章节正文", "comment_ids": ["C3"], "sub_requirement_ids": ["C3.1"], "reason": "..."}
]}
```

- **每个改动对应一个 edit id**，并与 `comment_ids` / `sub_requirement_ids` 绑定；这样回复信能精确引用。
- `op`：`replace`（全局唯一 `find`→`replace`；多处出现用 `occurrence` 或加长上下文）、
  `replace_in_paragraph`（`target` 段落内唯一）、`rewrite_paragraph`（整段重写）、`delete_paragraph`、
  `insert_after_paragraph` / `insert_before_paragraph`（`target` 段落 id）、`insert_after_section`
  （可带 `heading` 新增小节；`section` 可为 canonical 名如 methods/results/discussion/references/
  data_availability，或小节标题如 "Statistical analysis"）、`replace_section`、`append_section`、
  `delete_text`。
- **只改必须改的**：能改句就不重写整段，保留未涉及的文本逐字不变（脚本按原始 span 应用）。
- **不编造科学内容**：新增句子只写意见要求与基线能支持的内容；缺数据/文献细节时在正文用明确的占位/待确认
  表述并在证据/局限中说明（如 "[to be confirmed by the authors]"），**不要造数字、造引文、造结论**。
- 有意修改基线数字/单位时写 `"facts_exception": "依据（为什么改、改自哪里）"`，否则 `preserved_facts` 会
  告警并在门禁输出里列为待确认。

应用：

```bash
python3 "$SKILL/scripts/apply_edits.py" --baseline "$W/baseline.md" --edits "$W/edits.json" \
  --work "$W" --outdir "$O"
```

- 输出 `revised_manuscript.md`、`edit_results.json`、`change_map.json`、`change_map.md`。
- 看输出顶部：`edits: N total, M applied, K failed`。**任何 failed 都要修**：`E_EDIT_NOT_FOUND`（find 不是
  基线原文逐字片段 → 回 `baseline_outline.md` 复制）、`E_EDIT_AMBIGUOUS`（加长上下文或 `occurrence`）、
  `E_EDIT_TARGET`（段落 id 不存在）、`E_EDIT_OVERLAP`（两个 edit 的 span 重叠 → 合并或错开）、
  `E_EDIT_SECTION`（章节名写错）。
- 检查 `change_map.md` 的 revised location 列：`UNVERIFIED` 说明替换文本没在修改稿里定位到（通常是替换为空
  或文本被后续 edit 再改）——确认后在说明里解释或调整 edit。
- 读一遍 `revised_manuscript.md`：是否通顺、是否意外改动了不想改的地方、是否有未填的占位。

### Step 4 — 写 `responses.json` 与 `evidence.json`

`$W/responses.json`（模板 `templates/responses.template.json`；完整规则 `reference/response_schema.md`）：

```json
{"responses": [
  {"comment_id": "C1", "sub_requirement_ids": ["C1.1", "C1.2"],
   "decision": "accepted", "tone": "accept",
   "response_text": "对这条意见的实质回应（≥25 字符，说明改了什么/为什么）",
   "edit_ids": ["E01"], "evidence_ids": [], "limitations": ""}
]}
```

- `decision`：`accepted`（采纳并已改）/ `partially_accepted`（部分改，其余说明）/ `rejected`（不采纳，给理由）/
  `clarified`（澄清，无需改稿）/ `not_applicable`（不适用，给理由）。
- `tone`：`accept` / `clarify` / `polite_disagree` / `appeal`。
- **覆盖**：每个 sub-requirement 至少被一个 response 覆盖——用 `sub_requirement_ids` 精确列出，或
  `"covers_all": true` 覆盖该 comment 的全部子要求（一条 response 可列多个 id；同一 comment 可写多条
  response 分行处理不同子要求）。
- `accepted`/`partially_accepted` **必须**有 `edit_ids`（已成功应用的 edit）；`rejected`/`clarified`/
  `not_applicable` 要有实质理由（≥45 字符）；`partially_accepted` 要写 `limitations` 和/或 `evidence_ids`。
- 可选 `anchor`：修改稿中逐字存在的句子片段（脚本会定位到段落/行）；不放心的就省略，脚本会用 edits 的
  revised locator。
- 语气：接受就明确"改了什么"；澄清就引用依据；礼貌反驳就承认合理处再给证据；申诉要克制、事实先行。
  禁止"We thank the reviewer for this comment." 式空回复（response_text 必须包含处理结论与动作）。

`$W/evidence.json`（模板 `templates/evidence.template.json`）：

```json
{"items": [
  {"id": "EV1", "comment_id": "C2", "sub_requirement_ids": ["C2.5"],
   "type": "data", "status": "planned",
   "description": "公开仓库存放原始数据与分析代码",
   "source": {"file": "materials/reviewer-comments.md", "quote": "..."},
   "cannot_do_reason": "材料里没有仓库标识；需作者存档后补 DOI",
   "alternative": "已在 Data availability 写入公开存档承诺（E05）"}
]}
```

- `type`：experiment / analysis / data / citation / literature / clarification / text / other。
- `status`：`provided`（已有可查证供给，写清楚是什么/在哪）、`partial`、`planned`、`not_available`。
  非 `provided` **必须**写 `cannot_do_reason`；`partial`/`not_available` 写 `alternative`（替代说明）。
- 每条 `evidence_needed` 的子要求（需要补实验/数据/文献/重做分析）必须有 evidence 条目（用
  `sub_requirement_ids` 关联），或对应 response 用 `rejected`/`clarified`/`not_applicable` + 充分理由/limitations
  说明为什么不做。不能"已回答但无证据无边界的 accepted"。
- **不伪造**：没有做的实验/没下载的文献/没存档的数据，status 只能是 planned/not_available + 理由；
  不要写假 DOI、假批准号、假统计结果；正文里的占位要如实标记。

### Step 5 — 门禁组装

```bash
python3 "$SKILL/scripts/build_deliverables.py" --work "$W" --outdir "$O" --input /input
```

必须 `FINALIZE PASS`（退出码 0）。门禁检查并报错：
- `E_EDIT_FAILED` / `E_EDIT_ANCHOR_UNVERIFIED`：编辑失败或修改稿锚点不可定位。
- `E_COVERAGE`：有子要求没被回复覆盖。
- `E_RESPONSE_DECISION` / `E_RESPONSE_TONE` / `E_RESPONSE_TEXT`：字段缺失/非法/回复太短。
- `E_RESPONSE_NO_EDIT` / `E_RESPONSE_EDIT_UNKNOWN`：声称采纳却无已应用 edit / 引用了不存在的 edit。
- `E_RESPONSE_ANCHOR`：response 里的 `anchor` 不在修改稿中。
- `E_EVIDENCE_MISSING` / `E_EVIDENCE_REASON` / `E_EVIDENCE_STATUS` / `E_EVIDENCE_UNKNOWN`：证据规则。
- `W_FACT_CHANGED` / `W_FACT_UNEXPLAINED`：基线数字被改/丢失且无 `facts_exception` 依据 → 补依据或恢复原文。
- `W_PRIOR_COMMITMENT`（多轮）：上一轮承诺锚点不再存在 → 说明是有意改写还是回归。

按报错修 `edits.json` / `responses.json` / `evidence.json` / `comments.json`，重跑 Step 3–5。

`result.json` 契约字段映射：`deliverable`→`revised_manuscript.md`、`preserved_facts`→
`preserved_facts.json`、`evidence_map`→`evidence_checklist.md`、`change_log`→`change_map.md`，其余按关键字
（response/letter → `response_letter.md`；location/anchor → `change_map.json`；ledger/version →
`version_ledger.json`…）。语义特殊时先看 `$W/case_inventory.json` 的 `output_contract`，用
`--assign key=value` 覆盖。

### Step 6 — 收尾自检

- 打开 `response_letter.md` 从审稿人视角读一遍：每条意见是否被直接回答（不是答非所问）；
  "已修改"是否对应 `change_map` 里真实修订位置与原文片段；语气是否得体；未做到的是否明说并给理由。
- 打开 `revised_manuscript.md`：与基线对比（`change_map.md` 的 before→after）确认没有误改；
  占位是否标注；新增内容是否有来源/依据；是否只改了基线。
- `evidence_checklist.md`：每个需要证据的子要求都有 resolution；非 provided 条目有 `cannot_do_reason`。
- `preserved_facts.json`：`preserved` 数 + `changed_documented` + `unexplained_missing` 合理；
  有 `W_FACT_*` 警告就处理。
- `result.json`：`case_id` + 所有契约字段；`checks.gate == "PASS"`；`status` 为 `completed`。
- 交付目录只含文本；不提交预置答案；不声称真实实验/接收/审稿人逐字原文。

### 多轮返修（可选）

若 `/input` 或 `$W` 提供上一轮台账（`version_ledger.json`）：

```bash
python3 "$SKILL/scripts/build_deliverables.py" --work "$W" --outdir "$O" --input /input \
  --previous-ledger /path/to/previous_ledger.json
```

`version_ledger.json` 会累加 `rounds`，并逐条检查上一轮 edit 锚点是否仍在当前修改稿（`prior_commitments`：
`retained` / `not_found_in_current_revised`）——`W_PRIOR_COMMITMENT` 警告要在回复/变更日志里说明。

## 异常处理

- **找不到稿件/意见文件**：`read_case.py` 的 `manuscript_path` / `comments_paths` 不对时显式
  `--manuscript` / `--files` 指定；只有一个文件时把意见和稿件关系写清楚（如意见在 task.md 内，用
  `parse_comments.py --files task.md`）。
- **docx/pdf**：`index_manuscript.py` 自动转文本（需要 python-docx / PDF 文本工具，`probe_env` 会报）；
  转不了就如实说明并用可读文本替代（不要凭空编稿件）。扫描版 PDF 无文本层 → 标注限制，请人工提供文本。
- **意见清单只是摘要/被截断**：照实处理实际给出的意见，不假装看到完整审稿报告；在回复信范围说明与
  `changes.md` 写清"仅基于提供的摘要/指定基线"。`task.md` 明确说这是受控演练时，不得声称真实审稿人逐字要求。
- **意见互相冲突/意见本身有误**：在回复中礼貌指出并给依据（`clarify` / `polite_disagree`），在
  `limitations` 记录；不要静默忽略。
- **要求补实验/重分析而无法做**：`partially_accepted` 或 `rejected` + `evidence` 条目 `not_available`/
  `planned` + `cannot_do_reason` + 替代说明；正文只写已有/可支持的表述。绝不伪造数据或写"已补做"。
- **需要改数字**：先确认材料/稿件内部是否矛盾；确需改时写 `facts_exception` 说明依据，并在回复里说明；
  未确认的数字不要动。
- **拆解不准**：直接改 `comments.json`（保留 `flattened` 同步）；如果某条只是感谢/评价，保留为
  `statement` 并用 `acknowledgement`-style response 覆盖（带 `edit_ids` 可空、`decision: clarified` 或
  `accepted` 时仍要求 edit——纯致谢可用 `clarified` 并说明无需修改）。
- **输出要求 DOCX/PDF 等**：本 Skill 的编辑稿是 Markdown（可继续编辑、可 diff）；若契约要求特定格式，
  可在交付说明中说明 Markdown 是权威文本，或用环境工具转换（转换后仍以 `revised_manuscript.md` 为源，转换
  失败要如实标注，不要伪造）。
- **没有 case.json / output_contract**：默认交全套文件，`result.json` 仍含 `case_id`（未知则 null）与
  `deliverables`；在 notes 说明契约缺失。

## 参考

- `reference/edit_manifest.md` — `edits.json` 全部 op 语义、find/occurrence 规则、段落 id、facts_exception
- `reference/response_schema.md` — responses/evidence schema、decision/tone 分类、门禁规则逐条
- `reference/comment_taxonomy.md` — 意见类型/严重度/子要求拆分/证据需求判定与人工核对
- `reference/quality_checklist.md` — rubric 维度 → 可勾选自检清单
- `templates/edits.template.json`、`templates/responses.template.json`、`templates/evidence.template.json`
- `examples/synthetic_case/` + `examples/example_output/` — 合成示例（非正式案例）
- `scripts/selfcheck.py` — 25 项端到端自检（含覆盖/证据/facts/多轮/负例）

## 能力边界

- 不运行实验、不做统计分析、不访问网络核实文献/仓库；证据状态如实登记而非生成证据。
- 不判断科学结论本身的正确性——它由作者/编辑负责；本 Skill 保证回复、修改、定位、证据、版本四者一致且可核。
- 语言风格以修改稿语言为准；不自动"翻译"整篇稿件。
