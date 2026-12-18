# responses.json / evidence.json — 逐条回复与证据

## responses.json

```json
{"responses": [
  {"comment_id": "C1",
   "sub_requirement_ids": ["C1.1", "C1.2"],
   "decision": "accepted",
   "tone": "accept",
   "response_text": "……实质回应……",
   "edit_ids": ["E01"],
   "evidence_ids": [],
   "limitations": "",
   "anchor": "可选：修改稿中逐字存在的句子片段"}
]}
```

| 字段 | 说明 |
|---|---|
| `comment_id` | 必须是 `comments.json` 里的 `C1…` |
| `sub_requirement_ids` | 该回复覆盖的子要求（可多个）；或 `"covers_all": true` 覆盖整条意见的所有子要求 |
| `decision` | `accepted` / `partially_accepted` / `rejected` / `clarified` / `not_applicable` |
| `tone` | `accept` / `clarify` / `polite_disagree` / `appeal` |
| `response_text` | ≥25 字符的实质回应：说结论 + 做了什么/为什么；不接受空洞致谢 |
| `edit_ids` | 实际应用成功的 edit id；accepted / partially_accepted **必须**非空 |
| `evidence_ids` | 关联 `evidence.json` 的条目 id；引用不存在的 id 报错 |
| `limitations` | 未完成/部分完成/待作者确认/无法补做时的说明（partially_accepted 应填） |
| `anchor` | 可选；给出修改稿中逐字句子片段，脚本会定位段落/行；不存在则 `E_RESPONSE_ANCHOR` |

一条意见有多个子要求时可以写多条 response（不同 decision/edit/evidence），也可以一条 response 列出全部
`sub_requirement_ids`。**每个子要求至少被一条 response 覆盖**，否则 `E_COVERAGE`。

### decision / tone 选择

| 情况 | decision | tone | 必填 |
|---|---|---|---|
| 已按要求改了正文 | `accepted` | `accept` | `edit_ids` |
| 改了一部分，其余说明（如数据未存档） | `partially_accepted` | `accept` | `edit_ids` + `limitations` 或 `evidence_ids` |
| 不做，但有依据 | `rejected` | `polite_disagree`/`appeal` | `response_text` ≥45 字符 |
| 只解释、无需改稿 | `clarified` | `clarify` | `response_text` ≥45 字符 |
| 意见不适用于本稿 | `not_applicable` | `clarify` | `response_text` ≥45 字符 |
| 纯致谢/评价（无动作要求） | `clarified` | `accept` | `response_text` 说明无需修改 |

`response_text` 写作要点：先直接回答（采纳/部分采纳/不采纳），再说具体动作（引用 edit id 或位置），
再给依据；不冒犯、不过度承诺、不空话。语言与意见/稿件一致（中文意见中文回，英文意见英文回）。

## evidence.json

```json
{"items": [
  {"id": "EV1", "comment_id": "C2", "sub_requirement_ids": ["C2.5"],
   "type": "data", "status": "planned",
   "description": "公开仓库存放原始数据与分析代码",
   "source": {"file": "materials/reviewer-comments.md", "quote": "…"},
   "cannot_do_reason": "材料里没有仓库标识；需作者存档后补 DOI",
   "alternative": "已在 Data availability 写入公开存档承诺（E05）"}
]}
```

- `type`：`experiment` / `analysis` / `data` / `citation` / `literature` / `clarification` / `text` / `other`
- `status`：`provided`（确实有：写清是什么、在哪）/ `partial` / `planned` / `not_available`
- 非 `provided` 必须 `cannot_do_reason`；`partial`/`not_available` 建议写 `alternative`
- `source` 可写 `{file, quote}` / `{file, page}` / 自由描述；引用输入文件里的原句最可核
- **需要证据的子要求**：`comments` 中 `evidence_needed=true`（补实验/补数据/补文献/重做分析）时：
  - 有 evidence 条目（`sub_requirement_ids` 含该 id，或 `comment_id` 匹配且条目未限定子要求）→ 通过；
  - 或覆盖它的 response 为 `rejected`/`clarified`/`not_applicable` 且有充分理由（≥45 字符），或有
    ≥30 字符的 `limitations` → 通过；
  - 否则 `E_EVIDENCE_MISSING`。
- **禁止伪造**：没做的实验、没下载的文献、没存档的数据只能写 planned/not_available + 理由；不写假 DOI、
  假批准号、假统计量。正文里的占位明确标 `[to be confirmed by the authors]`。

## 门禁会报的错误（对照修）

| 错误 | 含义 |
|---|---|
| `E_RESPONSE_COMMENT` | comment_id 不在解析结果里 |
| `E_RESPONSE_SUBREQ` | 子要求 id 不属于该 comment，或未指定而该 comment 有多个子要求 |
| `E_RESPONSE_DECISION` / `E_RESPONSE_TONE` | 枚举值非法 |
| `E_RESPONSE_TEXT` | response_text 缺失或 <25 字符 |
| `E_RESPONSE_NO_EDIT` | accepted/partially_accepted 却没有 edit_ids |
| `E_RESPONSE_EDIT_UNKNOWN` | edit_ids 引用了未成功应用的 edit |
| `E_RESPONSE_RATIONALE` | rejected/clarified/not_applicable 的理由 <45 字符 |
| `E_RESPONSE_ANCHOR` | anchor 不在修改稿中 |
| `E_COVERAGE` | 子要求无 response |
| `E_EVIDENCE_*` | 证据字段/状态/关联/缺失/理由问题 |
| `E_EDIT_FAILED` / `E_EDIT_ANCHOR_UNVERIFIED` | 编辑失败或修改稿锚点定位不到 |
| `W_FACT_CHANGED` / `W_FACT_UNEXPLAINED` | 数字被改/丢失且没有 facts_exception / 没有 edit 解释 |
| `W_PRIOR_COMMITMENT` | 上一轮承诺的修改锚点在当前修改稿里找不到（多轮） |
