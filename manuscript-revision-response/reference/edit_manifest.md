# edits.json — 结构化编辑清单

`edits.json` 是修改的**唯一操作记录**：`apply_edits.py` 把它解析成基线文本上的原始 span，做唯一性/重叠检查，
再从后往前应用，未触及的文本逐字保留。每个 edit 有唯一 `id`（`E01`…），并绑定 `comment_ids` /
`sub_requirement_ids`，回复信才能精确引用"这处修改回应了哪条子要求"。

## 顶层

```json
{"summary": "一句话概括本轮修改", "edits": [ ... ]}
```

## 字段

| 字段 | 必填 | 说明 |
|---|---|---|
| `id` | ✓ | `E01`…；全局唯一（id 重复会失败） |
| `op` | ✓ | 见下表；缺省 `replace` |
| `find` | replace 类必填 | 基线中**逐字**出现的子串（不要省略号、不要改标点/空格；可跨行） |
| `occurrence` | 可选 | find 在全文出现多次时的第几次（1-based）；不给则必须唯一 |
| `target` | 段落类必填 | 基线段落 id（`P001`…，见 `baseline_outline.md`） |
| `section` | 章节类必填 | canonical 名（`methods`/`results`/`discussion`/`references`/`data_availability`/`ethics`…）或小节标题（如 `Statistical analysis`） |
| `heading` | 可选 | `insert_after_section` 新增小节时的标题（会写成 `## heading`） |
| `replace` | ✓* | 新文本（`delete_paragraph`/`delete_text` 可为空；读写类 op 必填） |
| `comment_ids` | ✓ | 回应的意见 id（`["C1"]`） |
| `sub_requirement_ids` | ✓ | 回应的子要求 id（`["C1.1"]`） |
| `reason` | ✓ | 为什么改（进 change_map/changes.md） |
| `evidence_ids` | 可选 | 相关证据条目 id（`["EV1"]`） |
| `facts_exception` | 条件 | 有意改基线数字/单位/引用时必须写依据；否则 `W_FACT_CHANGED` 警告 |

## op 语义

| op | 定位 | 行为 |
|---|---|---|
| `replace` | `find`（+ 可选 `occurrence`） | 替换该子串 |
| `delete_text` | `find` | 等价 replace 为空（删除） |
| `replace_in_paragraph` | `target` + `find` | 段内唯一替换 |
| `rewrite_paragraph` / `replace_paragraph` | `target` | 整段（不含换行）替换为 `replace` |
| `delete_paragraph` | `target` | 删除整段及其后的空行 |
| `insert_after_paragraph` | `target` | 在段落之后插入新段落（空行分隔） |
| `insert_before_paragraph` | `target` | 在段落之前插入新段落 |
| `insert_after_section` | `section`（+ 可选 `heading`） | 在该章节**末尾**（下一个章节标题之前）插入新段落/新小节；canonical 名匹配到有子小节的章节时自动放到最后一个子小节之后 |
| `append_section` | — | 在文末追加新段落 |
| `replace_section` | `section` | 保留标题，替换该章节正文 |

## 规则与常见错误

- **find 必须是基线原文的逐字片段**（空白字符会被原样匹配；跨行可以）。找不到 → `E_EDIT_NOT_FOUND`；
  出现多次又没给 `occurrence` → `E_EDIT_AMBIGUOUS`；给了 `occurrence` 越界 → `E_EDIT_OCCURRENCE`。
  建议从 `baseline_outline.md` 直接复制句子，或先用 `replace_in_paragraph` 限定段落。
- **不要重叠**：两个 edit 的 span 不能重叠（`E_EDIT_OVERLAP`）。同一句要改两处就合并成一个 edit，或拆成
  互不重叠的两段 find。
- **最小改动**：能 replace 一句就不 rewrite 整段；`rewrite_paragraph` 会丢掉段内未被引用的原措辞。
- **插入用新内容**：新增句子/段落/小节内容必须由意见要求与基线支持；缺依据的地方明确写占位
  （如 `[to be confirmed by the authors]`）并在 evidence/limitations 说明，不要造数据/文献。
- **编号引用**：如新增 `[3]` 引文，记得同时添加参考文献条目（通常用 `insert_after_section` section=`references`）。
- **事实例外**：基线内部矛盾（如摘要与结果数字不一致）确需更正时，写
  `"facts_exception": "依据：Results 表 x 与摘要不一致；以……为准"`，并在回复里说明；脚本会归为
  `changed_and_documented`。没有依据的不改。
- 改完跑 `apply_edits.py`：任何 `failed` 都要修到 0；`anchors_unverified` 也要处理（多为 `replace` 为空或
  替换文本被后续 edit 再次改写——合并 edit 即可）。
