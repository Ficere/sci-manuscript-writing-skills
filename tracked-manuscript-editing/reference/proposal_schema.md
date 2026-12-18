# 提议与一致性审查 Schema（reference）

## 1. proposal（work/proposals.json 中每项）

| 字段 | 必填 | 类型/取值 | 说明 |
|---|---|---|---|
| `change_id` | 是 | `[A-Za-z0-9][A-Za-z0-9_.-]{0,40}` | 唯一；被决定后不可修改 |
| `target_id` | 是 | workorder `target_ids` 之一 | 必须已在 `work/target_map.json` 映射到块 |
| `action` | 否 | `"annotate"`（默认） | 本任务只允许插入编辑注释 |
| `annotation` | 是 | string，≥80 字符 | 2–4 句编辑注释，见 `annotation_rules.md` |
| `classification` | 是 | `scientific_condition` / `limitation` / `traceable_clarification` | 与 workorder 的“科学条件/局限/可追溯澄清”对应 |
| `basis` | 是 | string，≥12 字符 | 为什么这条注释有依据、为什么需要 |
| `certainty` | 是 | `supported` / `uncertain` / `conflict` | `uncertain`/`conflict` 必须写 `uncertainty_note` |
| `uncertainty_note` | 条件 | string，≥10 字符 | 为什么不确定、缺什么材料/需谁确认 |
| `unresolved` | 是 | string 或 list | 没有就写 `"none"` / `[]`；有则具体写冲突/缺口 |
| `source_evidence` | 是 | 非空 list of `{locator, quote}` | `quote` 必须逐字出现在 `locator` 块中（≥8 字符） |
| `context_check` | 是 | `{locators: [...], reason: "≥20 字符"}` | 至少一个**非目标**定位符；reason 说明检查了哪个相关定义/方法/结果 |

**定位符（locator）**

- `SRC:<input 相对路径>#S####`：来源材料段落，编号来自 `work/source_blocks.json`
  （也可写 `source_id` 如 `S0003`）。
- `MS:<block_id>`：稿件块，id 来自 `work/ir.json` 的 `blocks[].block_id`。
- 支持范围写法 `SRC:file#S0001-S0003`（解析时使用起始块）。

**校验器会拒绝**

- quote 不是该块逐字子串（空白差异除外），或长度 <8；
- `annotation` 中出现目标块、所引证据块、`context_check` 引用块里都没有的数字，
  且没有 `certainty=uncertain` + `uncertainty_note`；
- `context_check` 只有目标块自身、或 locator 不存在、或没有 reason；
- 目标不在 workorder、未映射、`classification`/`certainty` 不在枚举；
- 修改已决定（accepted/rejected）的 `change_id`。

## 2. consistency_review（work/consistency_review.json）

```json
{
  "inspection_scope": {
    "targets": ["C01-P002", "C01-P004"],
    "related_locators": ["SRC:source/paper.txt#S0002", "MS:chapters-B0004"],
    "note": "本次检查了哪些章节与来源段落"
  },
  "terminology": [
    {"term": "residual activity", "definition": "…",
     "uses": [{"locator": "SRC:…#S0002", "quote": "逐字定义"},
              {"locator": "MS:chapters-B0003", "quote": "稿件里的逐字用法"}],
     "applies_to": ["C01-P002"], "consistent": true, "note": "…"}
  ],
  "reference_anchors": [
    {"label": "[1]", "locator": "SRC:…#S0005", "quote": "References: [1] …",
     "applies_to": ["C01-P002"], "note": "…"}
  ],
  "scientific_conditions": [
    {"condition": "samples quenched on ice before readout", "locator": "SRC:…#S0003",
     "quote": "Samples were quenched on ice before the colorimetric readout",
     "affects_targets": ["C01-P004"]}
  ],
  "source_conflicts": [
    {"topic": "40 °C half-life discrepancy",
     "statements": [{"locator": "SRC:…#S0006", "quote": "Earlier reports [1] describe …"},
                    {"locator": "MS:chapters-B0003", "quote": "In our assay …"}],
     "resolution": "unresolved",
     "note": "buffer composition differs; author must decide",
     "affects_targets": ["C01-P002", "C01-P004"]}
  ]
}
```

**硬性要求**

- `terminology` / `reference_anchors` / `scientific_conditions` 各 ≥1 条；`uses` 或顶层
  `locator+quote` 至少一组逐字证据；术语/锚点/条件本身非空。
- `source_conflicts` 可为 `[]`，但 `inspection_scope.note` 要说明已核对；非空时每条
  陈述都要逐字 quote，`resolution` 为 `resolved|unresolved`，`unresolved` 必须有 `note`。
- 每个目标都要被检查到：出现在 `inspection_scope.targets`，或在
  `affects_targets`/`applies_to` 中。
- 所有 locator 必须可解析、quote 必须逐字命中；否则门禁失败。
- 至少 2 个不同 locator（否则警告提示检查过少）。

## 3. target_map（work/target_map.json）

`{"<target_id>": "<block_id>"}`。自动映射优先 inline/comment marker 与正文中的 target id；
歧义时 `import_work.py` 会给出候选块，人工选择后重跑（已存在的映射优先保留）。

## 4. result.json 的必需字段

- `case_id`：原样保留；
- `output_contract` 的每个字段（除 `case_id` 外通常为相对路径，必须存在）；
- `status`：`ok`（全部目标已注释、无冲突标记）| `partial`（缺目标或存在 conflict 注释）|
  `failed`（导入/门禁失败，通常不产生）；
- `summary`、`deliverables`、`sources`、`uncertainty`、`unresolved`、`limitations`、`run`。
