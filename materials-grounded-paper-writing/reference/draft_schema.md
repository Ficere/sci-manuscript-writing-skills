# `draft.json` Schema 与写作模板

`draft.json` 是唯一需要 Agent 撰写的结构化稿；`validate.py` 校验它，`assemble.py` 渲染
`manuscript.md`/`manuscript.docx` 来源。**只写材料里存在的事实**。

## 顶层

```json
{
  "case_id": "CASE-001",
  "title": "Sleep Duration and Recall Accuracy in a Randomized Crossover Study",
  "language": "en",
  "meta": {"citation_style": "numeric",          // 可省略；以 case_context.citation_style 为准
           "allow_numbers": [{"value": "0.11", "reason": "只在材料明确给出时使用"}]},
  "sections": [ ... ],
  "figures": [ ... ],
  "tables": [ ... ],
  "gaps": [ ... ],
  "authors": "（可选）作者行，来自材料；没有就不写"
}
```

`meta.allow_numbers` 是最后手段：列表中的数字跳过材料匹配但会 `V11b_allow_numbers` warning；
**不要在材料没有时用它绕过**。

## section / paragraph

```json
{
  "heading": "Abstract",                 // 与 required_sections 对应（别名见 input_contract.md）
  "role": "abstract",                    // 可省略（按 heading 识别）；建议写上防止歧义
  "paragraphs": [
    {
      "text": "We examined whether sleep duration is associated with recall accuracy in 48 healthy "
              "adults. Recall accuracy was 0.82 after a full night of sleep and 0.71 after restricted "
              "sleep (p = 0.003) [@R1].",
      "evidence": ["M1", "M2", "T1", "R1"],
      "citations": ["R1"],
      "claims": [
        {"text": "Recall accuracy was 0.82 after a full night of sleep and 0.71 after restricted "
                 "sleep (p = 0.003) [@R1].",
         "evidence": ["M2", "T1", "R1"], "citations": ["R1"], "numbers": ["0.82", "0.71", "0.003"]}
      ]
    }
  ]
}
```

| 字段 | 必填 | 说明 |
|---|---|---|
| `text` | 是 | 段落原文；数字必须来自材料；引用用 `[@R1]` / `[@R1; @R2]`；不含 Markdown 标题/表格 |
| `evidence` | 是（声明段可为空，见下） | 证据定位列表：`M#` 材料段落、`T#` 表、`F#` 事实、`R#` 文献、`IMG#` 图、`S#` 来源、真实图注 `Fig. N`/`Table N`、或材料中逐字片段（≥12 字符） |
| `claims` | 推荐 | `{text, evidence, citations?, numbers?}`；`text` 必须是 `text` 的逐字子串（≥6 字符），且带 evidence；用于细粒度事实—来源映射 |
| `citations` | 可选 | 本段引用的 R#/bib key 列表；与正文 `[@…]` 标记一致；验证会检查键存在 |

**声明段（Data Availability/Funding/Conflicts/Author Contributions/Ethics/Acknowledgements）**：
- 材料有信息：照材料写成一句（不改数字/编号），`evidence` 指向材料段落（如 `M9`）。
- 材料没有：写 `"Not reported in the provided materials."`（或中文 `"所提供材料未说明……"`），
  `evidence` 可留空；同时在 `gaps` 里登记该项（`item` + `reason` + `needs_author_input`）。
- **不得**编造基金号、伦理批号、利益冲突或作者贡献。

**非声明正文段（Abstract/Introduction/Methods/Results/Discussion/Conclusion 等）**：每段
`evidence` 必须非空。只有 `keywords` 与声明段允许在说明缺失时为空。

## figures / tables

```json
"figures": [
  {"label": "Fig. 1",
   "caption": "Recall accuracy (mean proportion correct) after a full night of sleep and after restricted sleep.",
   "source": ["M6", "T1", "Fig. 1"],       // 图注/数据来源；必须可解析
   "from_figure": "IMG1"}                  // 或 "image": "/input/materials/figures/figure1.png"
],
"tables": [
  {"label": "Table 1", "caption": "Recall accuracy by condition.",
   "source": ["T1"], "from_table": "T1"}    // 直接用材料表格 T1 的列/行
]
```
- `label` 必须 `Fig. N` / `Table N`（中文 `图 N`/`表 N` 也接受解析）。
- `caption` ≥10 字符；`source` 非空且可解析。
- 没有真实图片：可只写 caption + source（**不要**生成假图或占位图），assembly 只输出图注，
  `exceptions` 记 `FIGURE_IMAGE_UNAVAILABLE`（status 可能 partial）。
- 没有真实表格数据：不要编造 `rows`；可把表格写成文字要点或注明材料缺口。
- 正文提到 `Fig. N`/`Table N` 必须在 draft 声明对应项；**不要**引用不存在的图/表。
- 表格 `rows` 中每个数字也必须在材料中；建议优先 `from_table`，避免抄写出错。

## gaps

```json
"gaps": [
  {"item": "Sample-size justification",
   "reason": "The provided materials do not report a power analysis or sample-size justification.",
   "needs_author_input": true}
]
```
任何材料缺失但论文模板要求的信息（样本量依据、伦理审批、基金、数据存放细节、未做的分析）
都在这里列出；不要在正文里用模糊措辞暗示已有该信息。`manuscript.md` 末尾会渲染
"Gaps and items requiring author confirmation"。

## 章节顺序与别名

核心章节顺序（若存在）：Abstract → Introduction → Methods → Results → Discussion → Conclusion；
声明段在 Conclusion 之后；References 由 assembly 生成并放最后。允许 `Results and Discussion`
合并标题（同时计两个角色）。`Methods and Materials`、`Materials and Methods` 都识别为 methods。
不要出现 Results 在 Methods 之前、Discussion 在 Results 之前、Conclusion 在 Results 之前。

## 写作模板（最小可交付）

```json
{
  "case_id": "CASE-001",
  "title": "Title grounded in the materials",
  "sections": [
    {"heading": "Abstract", "paragraphs": [{"text": "Background... We examined ... in N participants. The primary outcome was X after A and Y after B (p = ...).", "evidence": ["M1", "M3", "T1"]}]},
    {"heading": "Introduction", "paragraphs": [{"text": "Background claim from provided reference [@R1].", "evidence": ["R1", "M1"]},
                                                {"text": "We examined whether ...", "evidence": ["M2"]}]},
    {"heading": "Methods", "paragraphs": [{"text": "Design/sample/measures/analysis from materials.", "evidence": ["M4", "M5"]}]},
    {"heading": "Results", "paragraphs": [{"text": "Primary numbers with p/CI from materials.", "evidence": ["M6", "T1"], "claims": [{"text": "verbatim substring with numbers", "evidence": ["M6", "T1"], "numbers": ["..."]}]}]},
    {"heading": "Discussion", "paragraphs": [{"text": "Association-only interpretation + limits from materials.", "evidence": ["M6", "M7", "R1"]}]},
    {"heading": "Conclusion", "paragraphs": [{"text": "Association-only closing without new numbers.", "evidence": ["M6", "M7"]}]},
    {"heading": "Data Availability", "paragraphs": [{"text": "From materials or 'Not reported in the provided materials.'", "evidence": ["M8"]}]},
    {"heading": "Funding", "paragraphs": [{"text": "From materials or gap statement.", "evidence": []}]}
  ],
  "figures": [],
  "tables": [],
  "gaps": []
}
```

## 常见改写（保持事实不变）

| 材料原文 | 可写 | 不可写 |
|---|---|---|
| `Recall accuracy was 0.82 after a full night ... 0.71 after restricted sleep (p = 0.003)` | 同上数字/单位；可加 "in this sample" | "about 0.8"，"p < 0.01"（材料写 0.003 时改写 p 表示法要一致），编造差值 |
| `The difference between conditions was 0.11` | 0.11（材料有） | 若材料没给 0.11，不能自己算出来写 |
| `The sample was small and came from a single site` | 同义改写，语义一致 | 写成 "the sample was representative" |
| `Sleep was self-reported and sleep architecture was not measured` | 限制句 | 写成 "sleep architecture improved" |
| 参考文献表中 Smith 2019 `Sleep and memory consolidation` | `Sleep is thought to support memory consolidation [@R1].`（如果材料/文献支持） | 引用 [R1] 说它没说的结果；用没有的 `[@R9]` |
| 材料无伦理审批 | "Not reported in the provided materials." + gap | 编造伦理批号/日期 |
