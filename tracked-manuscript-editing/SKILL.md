---
name: tracked-manuscript-editing
description: 对给定学术稿件执行可追溯的局部编辑并导出可编辑文档：把 workorder 的目标段落对齐到章节块，逐条提出/接受/拒绝基于原文逐字引用的编辑性注释（scientific condition / limitation / traceable clarification），保留原文字节、表格、公式、题注与引用，维护版本谱系并实际做 diff/rollback/reapply，执行受控非法操作异常注入并证明状态不变，输出可编辑修订稿、原始/修订对照、证据映射、修改日志、版本记录与 HTML 预览。适用于「按修订工单给稿件加批注/修订追踪/接受拒绝每条改动/版本对比与回退/导出可编辑稿件和预览/学术写作客户端」等请求；输出 revised_manuscript、evidence_map、preserved_facts、change_log 及符合 output_contract 的 result.json。
---

# 可追溯的学术稿件编辑与导出

在**不改写原文**的前提下，对给定学术稿件执行一次真实的本地修订工作流：把组织方
`organizer_edit_workorder` 的每个目标段落对齐到可编辑章节块，为每个目标写**一条**
有来源依据的编辑性注释（科学条件 / 局限 / 可追溯澄清），逐条提议、接受或拒绝，
保留原文字节与全部未请求块，保留版本谱系并实际回滚/重放，记录受控非法操作异常，
最后导出可编辑修订稿、原始稿、证据映射、修改日志、版本史与真实 HTML 预览。

平台用官方 DeepSeek Harness 在 3 个固定案例上分别运行「基础 Agent」与「加载本 Skill
的 Agent」，对比实际效果（40）、使用增益（25）、创新增益（15）、可靠体验（10）、
生态贡献（10）。**本 Skill 不包含任何预置答案或正式案例输出**——每个案例都从
`/input` 的真实稿件与来源材料现场运行；本目录 `examples/` 只是自造的合成示例。

## 何时使用

- 「按 `organizer_edit_workorder` 给这份稿件的这些段落加编辑注释 / 局部修订」
- 「修订要能逐条接受或拒绝，保留原文，能 diff、回滚和重放」
- 「导出可编辑修订稿 + 原始稿 + 证据映射 + 修改记录 + 预览」
- 「学术写作客户端 / tracked academic editing / document export」

**不适用**：从零写论文、生成新实验数据、联网查文献、替作者做最终学术裁决
（冲突只标注并列入人工确认）。

## 不可违反的规则

1. **原文零改写**：只允许在目标段落之后**插入**一个明确标记的编辑性注释块
   （`<!-- EDITORIAL-ANNOTATION:BEGIN … --> … <!-- EDITORIAL-ANNOTATION:END … -->`）
   （JSON 章节则在目标对象上新增 `editorial_annotations` 列表）。原段落文本、表格、
   公式、题注、编号、引用、标题与未请求的块必须逐字节保留；导出后去掉标记块必须与
   原稿完全相同（`validate.py` 强制）。
2. **逐字证据**：每条注释至少 1 条 `source_evidence`：`{locator, quote}`；`quote` 必须
   是所引材料块中的**逐字**子串（空白差异除外）。`locator` 用
   `SRC:<相对路径>#S####`（来源材料段落）或 `MS:<block_id>`（稿件块）。
3. **不新增材料外事实**：注释中出现的数字必须能在目标段落或所引证据/交叉核对块中找到；
   找不到就删掉、补引用，或标 `certainty: "uncertain"` 并写 `uncertainty_note`。
4. **明确区分编辑注释与原文**：注释块由脚本自动加 `Editorial annotation … not part of the
   original publication` 标签；注释正文本身也要用编辑口吻（“This note records …”），
   不得改单位、改数字、补造实验、替作者下结论。
5. **每个目标恰好一条接受的注释**。可对同一目标提多个候选，但只接受一个；其余
   `reject` 并写理由。无法完成的目标不得硬编，导出会标 `partial` 并列入 `unresolved`。
6. **一致性审查不是机械盘点**：写 `consistency_review.json`，记录目标涉及的术语
   （terminology）、引用锚点（reference_anchors）、科学条件（scientific_conditions）、
   未解决来源冲突（source_conflicts）与检查范围；每条注释的 `context_check` 必须列出
   至少一个**非目标**定位符并说明检查了哪个相关定义/方法/结果。
7. **版本不可篡改**：accept/reject/rollback/reapply 都追加到 `decisions.jsonl`；rollback
   与 reapply 生成**新版本**并校验 hash（reapply 必须逐字节复现来源版本），不重写历史。
8. **受控非法操作是故意注入**：`faults.py` 在 sandbox 副本上触发真实非法操作
   （未知 change、重复接受、引用不逐字、发明数字、未知目标、重复目标注释、拒绝已接受、
   重复拒绝、未 reconsider 接受被拒项、回滚不存在版本、重放当前版本），每个都必须抛出
   预期错误码且状态 hash 不变；它们**不是**平台故障。
9. **诚实状态**：缺材料、目标未映射、来源冲突、未确认事项写入 `uncertainties.json` /
   `change_log.json` 的 `human_confirmations` 与 `result.json.status`（`ok|partial|failed`），
   不声称未做的检查或分数。

## 运行契约

| 项 | 约定 |
|---|---|
| Skill 目录 | `/skills/weekly-skill`（含 `SKILL.md`、`scripts/`、`reference/`、`templates/`、`examples/`） |
| 输入 | `/input/case.json`（`case_id`、`task_instruction`、`output_contract`、`organizer_edit_workorder.target_ids` 等）、`/input/task.md`、working chapters（Markdown/TXT/JSON/DOCX/HTML）、来源材料（TXT/MD/HTML/JSON/PDF/DOCX） |
| 工作目录 | `/app/work` |
| 输出目录 | `/app/output` |
| 预算 | 64 次模型请求、900 秒、每次 16384 token；先出可交付结果再迭代 |
| 资源限制 | 文本资源 ≤50 文件、单文件 ≤500KB、总计 ≤2MB、无符号链接；**仅用 Python 3 标准库** |
| 输出 | `revised_manuscript.md`（或 `.json`）、`revised/`、`original/`、`original_manuscript.md`、`annotations.json`、`evidence_map.json`、`preserved_facts.json`、`consistency_review.json`、`change_log.json`、`version_history.json`、`edit_receipts.json`、`fault_injections.json`、`uncertainties.json`、`diff_report.md`、`preview.html`、`result.json` |
| result.json | **必含 `case_id` + `output_contract` 每个字段**（除 `case_id` 外值为相对路径，文件必须存在），另含 `status`、`summary`、`deliverables`、`sources`、`uncertainty`、`limitations` |

## 工作流（Step 0–8，命令可直接复制）

以下命令均在 Skill 根目录执行；`PY=python3`，`W=/app/work`，`O=/app/output`。

### Step 0 — 探测环境与输入

```bash
python3 scripts/probe_env.py /input
ls -R /input | head -100
cat /input/case.json
```

记录：`case_id`、`output_contract` 字段、`organizer_edit_workorder.target_ids` 与
`task`/`operation_requirements`/`consistency_scope`/`boundaries`/`source_fidelity`。

### Step 1 — 导入稿件、来源与工单（生成不可变 IR 与导入回执）

```bash
python3 scripts/import_work.py --input /input --work /app/work
# 自动发现不理想时显式指定（路径相对 /input）：
python3 scripts/import_work.py --input /input --work /app/work \
  --manuscript manuscript/working_chapters.md --source source/paper.pdf
```

输出：`work/ir.json`（块、偏移、`target_map`、目标）、`work/source_blocks.json`
（可引用来源段落 `SRC:…#S####`）、`work/target_map.json`、`work/receipts/import_receipt.json`
（输入 sha256 + 块数 + 导入回执）。终端会打印每个 `target_id -> block_id`。

- 若某目标显示 `UNMAPPED`：在 `work/ir.json` 的 `blocks` 里找到该目标对应段落
  （正文里出现 target id、或 `target_markers` 命中），编辑 `work/target_map.json`
  （`{"C01-P002": "chapters-B0007"}`）后重跑 Step 1。**不要**把注释挂到相邻的错误段落。
- 支持 Markdown/TXT（偏移插入）、JSON working chapters（结构化
  `editorial_annotations`）、DOCX/HTML（用标准库转成 `work/chapters/*.md` 并记录转换；
  原件另存）。

### Step 2 — 阅读目标与相关章节，做一致性审查（Agent 的领域工作）

1. 读 `work/ir.json` 中每个目标块及其**所在章节**；再读相关的定义/方法/结果块
   （至少每个目标 1 个非目标块），以及来源材料 `work/source_blocks.json` 中对应段落。
2. 在来源材料中找可支撑注释的**逐字句子**：实验条件（温度/时间/浓度/样品处理/仪器）、
   术语定义、方法假设、局限、单位与引用锚点、与目标表述冲突的陈述。
3. 写 `work/consistency_review.json`（字段见 `reference/proposal_schema.md`）：
   - `terminology`：≥1 条，术语 + 定义 + 来源/稿件中的逐字用例（`uses`）+ `applies_to`；
   - `reference_anchors`：≥1 条，引用标号/文献 + 逐字引用锚点；
   - `scientific_conditions`：≥1 条，条件 + 逐字依据 + `affects_targets`；
   - `source_conflicts`：逐条列冲突双方（`statements` 每条都要逐字 quote）+
     `resolution: resolved|unresolved` + `note`；确实没有冲突就写 `[]`，并在
     `inspection_scope.note` 说明已核对；
   - `inspection_scope`：`targets` 列出**全部**目标；`related_locators` 列出检查过的
     相关块/来源段落。
4. **非机械盘点的要求**：至少两条不同定位符的逐字证据；每条注释的 `context_check`
   引用一个非目标块并写清检查了什么（定义是否一致？条件是否适用于目标？冲突是否影响结论？）。

### Step 3 — 为每个目标写注释并提交提议

在 `work/proposals.json` 里为每个目标写 1 条（可多写候选，最终只接受 1 条）：

```json
[
  {
    "change_id": "E01",
    "target_id": "C01-P002",
    "action": "annotate",
    "annotation": "2–4 句编辑性注释：复述条件/局限/冲突 → 引出来源 → 说明边界与不确定；不改写原文。",
    "classification": "scientific_condition",
    "basis": "为什么这条注释有依据、为什么需要它（≥12 字符）",
    "certainty": "supported",
    "uncertainty_note": "",
    "unresolved": "none",
    "source_evidence": [
      {"locator": "SRC:source/paper.txt#S0003", "quote": "来源中的逐字句子"}
    ],
    "context_check": {
      "locators": ["MS:working_chapters-B0004", "SRC:source/paper.txt#S0002"],
      "reason": "说明了检查了哪个相关定义/方法/结果以及如何影响这条注释"
    }
  }
]
```

提交并校验（失败会给出具体错误与最相近的来源块提示，原子失败、不写状态）：

```bash
python3 scripts/track.py propose --work /app/work --changes /app/work/proposals.json
python3 scripts/track.py status  --work /app/work
```

**怎么写好一条注释（评分核心）**

- 长度 ≥80 字符、2–4 句；**科学内容优先**：目标声称某数值/趋势/方法 → 注释补上来源里
  的测量条件、适用边界、术语定义、相关冲突或引用锚点；目标是局限 → 注释把边界与来源
  对齐，不夸大也不推翻。
- 只使用来源逐字支持的内容；来源没写的内容写成“not stated / not established in the
  supplied material”并列入 `unresolved` 或 `uncertainty_note`。
- 行文明确是编辑注释（“This note records … / This editorial note …”），不是替作者改写。
- 保留原术语与单位；发现来源与稿件单位/术语不一致时**不要静默修正**，写进注释与
  `source_conflicts` / `unresolved`。
- 数字守卫：注释中的每个数字都必须出现在目标块、所引证据块或 `context_check` 引用块里。
- `certainty`：`supported`（全部有逐字依据）；`uncertain`（存在无法从材料解决的疑点，
  必须写 `uncertainty_note`）；`conflict`（来源互相冲突，需人工确认）。后两者会进入
  `human_confirmations`。

### Step 4 — 逐条接受 / 拒绝修订

对每条提议单独决定（每次 accept 生成新版本；reject 不改内容但留审计记录与理由）：

```bash
python3 scripts/track.py accept --work /app/work --change E01 --reason "source-grounded condition"
python3 scripts/track.py reject --work /app/work --change E02 --reason "less specific than E01; same target"
python3 scripts/track.py accept --work /app/work --change E03 --reason "flags unresolved source conflict"
```

- 同一目标已有接受的注释时，接受另一条会报 `E_TARGET_ALREADY_ANNOTATED`；先 `reject`
  另一条，或对已接受项用 `versioning.py rollback`。
- 已拒绝的变更要重新接受必须 `--reconsider --reason "…"`；已接受的不允许 reject。
- 若某目标确实无法给出有依据的注释：不要硬写；在 `consistency_review` 与
  `unresolved` 说明，导出会是 `partial`（会扣完整性分，但诚实）。

### Step 5 — 版本对比、回滚与重放（workorder 明确要求）

```bash
python3 scripts/versioning.py list   --work /app/work
python3 scripts/versioning.py verify --work /app/work
python3 scripts/versioning.py diff   --work /app/work --from 1 --to 4 --out /app/work/version_diff_1_4.md
python3 scripts/versioning.py rollback --work /app/work --to 1 --reason "demonstrate rollback to imported base"
#   此时当前版本 = v1 内容；把刚才被回滚掉的接受集重新应用：
python3 scripts/versioning.py reapply  --work /app/work --from 4 --reason "restore accepted annotations exactly"
python3 scripts/versioning.py verify --work /app/work
```

- 先 `diff` 记录版本差异；`rollback` 生成新版本（内容 = 目标版本，hash 校验）；
  再 `reapply` 从被回滚前的版本重放接受集，**必须逐字节复现**该版本的
  `content_sha256`（`verified_against_source: true`），并再次 `verify`。
- 若先回滚后新增了其它变更再 reapply 会 hash 不匹配——这是预期保护；先 reapply 再做新
  接受，或新建版本再回滚。

### Step 6 — 受控非法操作异常注入（真实执行、状态不变）

```bash
python3 scripts/faults.py --work /app/work
```

在 `work/_fault_sandbox` 副本上执行 11 类非法操作（未知 change、重复接受、拒绝已接受、
回滚不存在版本、重放当前版本、不逐字引用、发明数字、未知目标、同目标第二条注释、
重复拒绝、未 reconsider 接受被拒项）。每项记录预期错误码、返回码、错误是否命中、
sandbox 状态 hash before/after 与真实 work 状态 hash；要求全部 `unchanged: true` 且
`status: pass`。**这些是故意注入的故障（deliberate fault injections），不是平台故障**。

### Step 7 — 导出可编辑修订稿、原始稿、证据与预览（自动过门禁）

```bash
python3 scripts/export.py --work /app/work --outputs /app/output
python3 scripts/validate.py --work /app/work --outputs /app/output --strict
```

`export.py` 会：自动确保故障注入记录存在 → 校验工作状态（不通过直接失败）→ 生成
`original/`、`revised/`、`revised_manuscript.md`（或 `.json`）、`original_manuscript.md`、
`annotations.json`、`evidence_map.json`、`preserved_facts.json`、
`consistency_review.json`、`change_log.json`、`version_history.json`、
`edit_receipts.json`、`uncertainties.json`、`diff_report.md`、`preview.html`、
`fault_injections.json`、`result.json`，最后自动运行输出校验：

- 去掉 `EDITORIAL-ANNOTATION` 标记块后的修订章节 **逐字节等于原稿**；
- `original/` 副本与输入字节一致；JSON 原值未被改动（只新增
  `editorial_annotations` / `editorial_metadata`）；
- 每条接受的注释证据逐字命中、含 `context_check`、无未支持数字；
- `consistency_review` 覆盖全部目标；`fault_injections` 通过；
- `result.json` 含 `case_id` 与所有 `output_contract` 字段且路径存在。

### Step 8 — 交付前人工复核

打开 `preview.html` 与 `diff_report.md` 复核：每个目标段落原文在、注释在、明显标为
编辑注释；表格/公式/引用/标题未变；版本表含 accept、rollback、reapply；`result.json`
的 `status`、`uncertainty`、`unresolved` 与实际一致。**不要**把自检/合成示例冒充正式
案例结果；不要写不存在的 benchmark 分数。

## 输入格式与容错

| 情况 | 处理 |
|---|---|
| 稿件为 Markdown/TXT | 原生偏移插入；原字节保留（最优先路径） |
| 稿件为 JSON（chapters/paragraphs/blocks，带 `id` 字段） | 结构化插入 `editorial_annotations`；保留所有原值 |
| 稿件为 DOCX/HTML | 标准库转 `work/chapters/*.md`（记录转换），原件复制到 `original/`；在报告注明转换限制 |
| 目标 id 不在正文 | 查 `work/target_map.json` 的候选；手工修正映射后重跑 Step 1 |
| 多个候选块含目标 id | `import_work.py` 提示候选；选段落块，不选标题/表格/公式 |
| 来源 PDF 无文本层/无法提取 | `probe_env.py` 报告；尝试 `pdftotext`/`pymupdf` 若可用；否则只能用稿件内已有材料做证据并如实标注局限，不编造引文 |
| 目标段落本身是表格/公式/标题 | 不往里插；映射到相邻正文段落或标未完成（不得改结构） |
| `output_contract` 字段名不固定 | `export.py` 按关键词映射（deliver/evidence/facts/change/version/preview/uncertain…），未知字段写到 `contract_extra/<key>.json` 并在 `result.json` 索引 |
| 某目标无法完成 | 不写伪证据；导出 `status: partial`，`unresolved` 列出缺失目标 |

## 脚本清单

| 脚本 | 作用 |
|---|---|
| `probe_env.py` | 探测输入文件、Python 与可选 PDF/DOCX/渲染工具 |
| `mslib.py` | 文本/JSON/DOCX/PDF 提取、块切分、quote 匹配、注释标记剥离与保真比较 |
| `import_work.py` | 发现并导入稿件/来源/工单，生成 IR、来源块、目标映射与导入回执 |
| `tracklib.py` | 提议校验（逐字 quote、数字守卫、context_check、枚举）+ 确定性渲染 |
| `track.py` | `propose` / `accept` / `reject` / `status`：逐条修订状态机与审计 |
| `versioning.py` | `list` / `diff` / `rollback` / `reapply` / `verify`：版本谱系与 hash 校验 |
| `faults.py` | sandbox 中真实触发非法操作，记录预期错误与状态不变证据 |
| `export.py` | 生成全部交付物、证据映射、预览与 `result.json`，并跑最终门禁 |
| `validate.py` | 工作状态与输出产物的质量门禁（保真/证据/版本/故障/契约） |
| `selfcheck.py` | 合成案例端到端自检（含正例、负例与故障注入） |

## 最小调用示例（合成示例，非正式案例）

`examples/synthetic_case/` 是自造的两章稿件 + 合成来源 + 3 个目标；`examples/example_output/`
是运行后的完整输出（`result.json` 等）。复现：

```bash
cd /skills/weekly-skill
python3 scripts/selfcheck.py --work /tmp/edit-selfcheck
# → RESULT: PASS (74/74 checks)
```

本地环境要求：Python 3.9+（标准库即可；无需第三方包、无需联网）。
