# 审稿意见分类、子要求拆解与证据需求

`parse_comments.py` 是**启发式草稿**。它做三件事：把意见文件切成 `C1…` 条目；把每条意见拆成原子子要求
`C1.1…`；给每条意见/子要求贴类型、严重度、证据需求。它不可能百分百准确——**回复前必须人工核对并把
`comments.json` 改对**（尤其是跨越句子的隐含要求、合并句、多问句）。

## 意见类型（`type`）

| type | 典型内容 | 常见回应路线 |
|---|---|---|
| `methodology` | 实验设计、对照、样本量、重复、随机化、盲法、动物模型 | 补方法描述/承认局限/补实验（evidence） |
| `statistics` | 检验选择、多重比较、效应量、置信区间、p 值报告、重分析 | 补统计报告 + 必要时重分析（evidence） |
| `data` | 原始数据、代码、数据可用性、补充表、样本特征 | 数据声明/仓库/补充材料（evidence） |
| `citation` | 补充文献、引用错配、与先前工作比较 | 加引文与讨论（evidence） |
| `clarity` | 表述不清、逻辑跳跃、术语未定义 | 改写/补充解释 + 定位 |
| `accuracy` | 内部矛盾、数字不一致、图注错误 | 核实后更正（必要时 facts_exception） |
| `writing` | 语言、结构、冗长、过度声明、语气 | 改写（不改变事实） |
| `format` | 格式、图表规范、行号、补充材料、单位 | 格式修改 |
| `ethics` | 伦理审批、知情同意、利益冲突、注册 | 补声明（常需作者提供编号 → partial/planned） |
| `other` | 其它 | 按实际 |

## 子要求拆解规则

1. **句子边界**：`. ! ? 。！？ ; ；` 处切分。
2. **枚举拆分**：`(1)(2)(3)`、`1) 2)`、`(a)(b)`、`第一，第二，` 等至少两处标记 → 逐项拆开。
3. **行动句 vs 评价句**：带行动动词（add/clarify/report/provide/cite/describe/correct/rewrite/perform…；
   补充/说明/提供/引用/改写/更正/重做…）的是要求；纯评价/致谢是 `statement`/`acknowledgement`。
4. **保留原始顺序**：id 按出现顺序 `C1.1, C1.2 …`；人工调整时保持编号稳定（回复/证据都引用它）。

人工核对清单：
- [ ] 一条意见里的多个要求是否都拆出来了（如"改语言 + 补限制 + 说明因果"三段）；
- [ ] 是否有隐含要求被漏掉（"we are not convinced by the statistical analysis" → 要求说明统计方法/补分析）；
- [ ] 是否把"感谢/很好"误当要求（保留一个致谢回应即可）；
- [ ] 多问句（"Did you…? If not, please…"）是否拆成问答两部分；
- [ ] 意见文本是否有截断/重复/编号错乱（在回复范围说明里如实写）。

## 严重度（`severity`）

- `major`：涉及补实验/补数据/重分析/逻辑或结论成立性地基/主要方法缺陷，或措辞含 major/must/essential/
  critical/fundamental/主要/严重/核心。
- `minor`：语言、格式、小澄清、建议；措辞含 minor/typo/suggestion/建议。
- 判断只影响回应策略与优先级，不影响覆盖要求：**minor 也必须逐条回**。

## 证据需求（`evidence_type` / `evidence_needed`）

- `experiment`：要求做新实验/补验证/重复实验/动物或湿实验（perform/conduct new experiment、补做实验、
  重复实验、动物实验…）
- `analysis`：要求重做/补充分析（re-analyze、re-run、more analysis、sensitivity/subgroup analysis、power
  analysis、重做分析、补充分析、敏感性分析、亚组分析…）
- `data`：要求提供数据/代码/样本特征/补充表（provide raw data、data and code、补充数据、公开数据…）
- `citation`：要求补充/讨论文献（cite、prior work、add references、引用、补充文献…）
- 纯报告澄清（"report the exact test used"、"state whether a correction was applied"）通常**不**强制
  新证据：属于 `clarity`/`statistics` 的正文修改；但如果需要实际重算/补统计量，就是 `analysis`。
- **人工修正**：若你认为某子要求实际需要新证据而解析标了 `evidence_needed: false`，在 `comments.json` 里
  改 `evidence_type`/`evidence_needed` 并在回复/证据里体现；反之亦然。门禁以 `comments.json` 为准。

## 与回复/证据的对应

| 子要求 kind | 建议 decision | 需要的 edit / evidence |
|---|---|---|
| `add_experiment` | accepted（若已补）/ partially_accepted 或 rejected（不能补） | 不能补时 evidence `not_available` + cannot_do_reason；正文不写假结果 |
| `add_analysis` | accepted（若已补）/ partially_accepted | evidence `analysis`（provided/partial）；正文报告新增分析 |
| `add_data` | accepted/partially_accepted | evidence `data`（provided/planned）；正文更新数据声明 |
| `add_citation` | accepted | edit 加引文 + 参考文献条目；evidence `citation`（细节不全 → partial + cannot_do_reason） |
| `clarify` / `rewrite` / `correct` | accepted（改稿）/ clarified（无需改） | edit 文本修改（无需 evidence） |
| `format` | accepted | edit 格式修改 |
| `acknowledgement` / `statement` | clarified / accepted | 纯致谢可无 edit；陈述性评价可补说明后 accepted+edit |
