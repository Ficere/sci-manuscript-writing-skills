# SUBMISSION — 可追溯的学术稿件编辑与导出（Tracked Academic Editing and Document Export）

## 好任务

**真实问题**：学术稿件被改一版，作者最怕的不是“改得不好看”，而是：原文被悄悄重写、
数字/单位/术语被顺手“修正”、引用和编号对不上、不知道哪句是编辑加的、改完不能逐条
接受或拒绝、回退和恢复没有记录、导出后表格/公式/题注/参考文献散了。AI 改稿常见失效
正是“整段推倒重写 + 交付一段回填不进稿件的文字 + 过程不可核验”。

**为什么值得做**：真实投稿/返修流程要求：修改落在指定段落且保留原文；每处改动可定位、
有依据、能逐条接受/拒绝；版本可对比、可回滚、可重放；来源冲突不被静默抹平；导出文档
可继续编辑。这些恰好是 `organizer_edit_workorder` 明列的 operation requirements（导入
回执、逐条接受/拒绝、版本对比与回滚/重放、受控非法操作、可编辑稿件 + 证据映射 + 导出预览）
与 consistency scope（术语、引用锚点、科学条件、未解决冲突）。

**边界**：不做整篇重写、不做新实验、不联网查文献、不替作者做最终学术裁决；所有无法从
材料解决的事项都显式留作人工确认。

## 好作品

**入口**：`SKILL.md`（合法 `name`/`description` frontmatter；触发条件、不可违反规则、
运行契约、Step 0–8 可复制命令、注释写作规则、异常表、限制），读取后可独立照做。

**文件清单**（`outputs/` 提交包只含文本；实际工作流在运行时写 `/app/work` 与 `/app/output`）：

| 目录 | 内容 |
|---|---|
| `SKILL.md` | 主流程与全部规则 |
| `scripts/probe_env.py` | 探测输入/环境/可选 PDF 与渲染工具 |
| `scripts/mslib.py` | 文本/JSON/DOCX/PDF 提取、块切分、逐字 quote 匹配、注释标记剥离与 JSON 保真比较 |
| `scripts/import_work.py` | 发现并导入稿件/来源/工单，生成不可变 IR、`SRC:…#S####` 来源块、`target_map` 与导入回执（输入 sha256 + 块数） |
| `scripts/tracklib.py` | 提议校验（逐字 quote、数字守卫、非目标 context_check、枚举、不可变性）+ 确定性渲染 |
| `scripts/track.py` | `propose` / `accept` / `reject` / `status`：逐条修订状态机、决策审计（before/after hash）、逐项回执 |
| `scripts/versioning.py` | `list` / `diff` / `rollback` / `reapply` / `verify`：版本谱系，回滚/重放 hash 校验，重放逐字节复现 |
| `scripts/faults.py` | 在 sandbox 副本真实触发 11 类非法操作，记录预期错误码与状态 hash 前后不变；真实 work 只读 |
| `scripts/export.py` | 生成原始/修订章节、合并稿、注释、证据映射、保真记录、变更日志、版本史、回执、diff 报告、HTML 预览、`result.json`；自动跑门禁 |
| `scripts/validate.py` | 工作状态与输出产物门禁：字节级保真、逐字证据、一致性审查、版本一致性、故障记录、契约字段 |
| `scripts/selfcheck.py` | 自造合成案例端到端自检（74 项断言，含 7 组负例） |
| `reference/` | 工作流与错误码、schema、注释写作规则与反例、导出/版本/故障表、质量清单 |
| `templates/` | `proposals.template.json`、`consistency_review.template.json` |
| `examples/` | 合成输入（稿件/来源/工单/提议/一致性审查）与完整示例输出（明确标注示例，非正式案例） |

**关键设计（对照评分点）**：

- **改得准**：注释只插入目标段落之后，并以 `EDITORIAL-ANNOTATION` 标记块包裹；脚本校验
  quote 逐字命中、annotation 不引入无来源数字、context_check 指向非目标块并说明检查内容。
  `validate.py` 在导出后断言“去掉标记块 == 原始字节”，表格/公式/引用/标题/编号不可能被改。
- **改得可追溯**：每条注释有 `change_id`、target、classification、basis、certainty、
  `source_evidence`（locator + 逐字 quote）、`context_check`、proposal hash；每条
  accept/reject/rollback/reapply 进入 `decisions.jsonl` 并记录 before/after 状态 hash；
  `change_log.json`/`edit_receipts.json`/`version_history.json`/`diff_report.md` 可独立复核。
- **格式不塌**：Markdown/TXT 用原字节偏移插入；JSON working chapters 用结构化
  `editorial_annotations`；DOCX/HTML 用标准库转换并保留原件副本；不往表格/公式/标题内部插。
- **版本可用**：`accept` 生成版本；`diff` 输出注释级 + 统一 diff；`rollback` 生成新版本并
  校验复现目标版本 hash；`reapply` 重放接受集并**逐字节复现**来源版本（自检 v6 == v4）；
  `verify` 重渲染所有版本比对记录 hash。
- **异常安全**：11 类受控非法操作（未知/重复 change、重复目标、非逐字 quote、发明数字、
  未知目标、拒绝已接受、回滚缺失版本、重放当前版本、未 reconsider 接受被拒项）真实触发，
  全部命中预期错误码且状态 hash 不变；`fault_injections.json` 随产物导出，且明确标注为
  故意故障注入。
- **诚实与边界**：无法完成的目标不硬编，导出 `partial` 并进入 `unresolved`；来源冲突
  `unresolved` 进入 `human_confirmations`；`uncertainties.json` 记录不确定项与限制；
  `result.json` 含 `case_id` + 全部 `output_contract` 字段（未知字段也会生成索引文件）。

**怎么用（最小示例）**：

```bash
python3 scripts/import_work.py --input /input --work /app/work
# Agent 读目标+相关章节+来源，写 consistency_review.json 与 proposals.json
python3 scripts/track.py propose --work /app/work --changes /app/work/proposals.json
python3 scripts/track.py accept --work /app/work --change E01 --reason "source-grounded condition"
python3 scripts/track.py reject --work /app/work --change E02 --reason "less specific; same target"
# ...逐条决定；versioning.py diff / rollback --to 1 / reapply --from 4
python3 scripts/faults.py --work /app/work
python3 scripts/export.py --work /app/work --outputs /app/output
```

适用条件：有明确 `target_ids`（或在 `target_map.json` 手工映射）的稿件 + 可读来源材料；
不依赖第三方包、不联网。限制：来源为扫描 PDF 且无可用文本提取时只能使用稿件内材料并
如实标注；预览为自包含 HTML（不假设有 PDF/DOCX 渲染器）。

## 好效果

**本地可复现证据（合成案例，非平台分数）**：

```bash
python3 outputs/scripts/selfcheck.py --work work
# RESULT: PASS (74/74 checks)
```

- 74 项断言覆盖：导入/目标映射/回执、一致性审查、4 条提议（含同目标候选）、accept×3 +
  reject×1、版本 1→6（导入、3 次接受、rollback 到 v1、reapply v4 后 hash 逐字节一致）、
  11 项受控故障注入（全部 `error_matched=true` 且 `unchanged=true`，真实 work 状态不变）、
  导出 15 个产物、`result.json` 契约字段全部指向存在文件、去掉注释块后逐字节等于原稿、
  表格/公式/引用保留、预览包含原文与注释、证据映射完整。
- 7 组负例：非逐字 quote、注释发明数字、未知目标、篡改修订稿原句、非逐字一致性审查、
  缺失故障记录、已接受注释证据损坏（导出被拒）——全部被对应门禁拒绝。
- 确定性：同一输入重复渲染/导出，版本 `content_sha256` 可复算一致（`versioning.py verify`）。
- JSON working chapters 另做过导入→导出冒烟（结构化 `editorial_annotations`，原值不变）。

**相对基础 Agent 的改进（由平台在固定 3 案例 × 3 次重复上判定，本提交不声称分数）**：
基础 Agent 容易直接改写原段落、把引文写成转述、无版本/回执、无法证明异常时状态不变；
本 Skill 把这些约束变成可执行门禁：`validate.py` 拦截改原文/非逐字证据/无依据数字，
`track.py` 强制逐条决定并留审计，`versioning.py` 证明 diff/回滚/重放一致，`faults.py`
真实演示异常安全，`export.py` 一次产出可编辑稿件 + 证据映射 + 修改记录 + 真实预览。
平台按“实际效果 / 使用增益 / 创新增益 / 可靠体验 / 生态贡献”与 GitHub 公开链接评分；
本提交**尚未在平台运行，无任何 benchmark 分数**，不编造对照结果。
