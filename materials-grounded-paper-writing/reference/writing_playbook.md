# 写作手册：四问与章节写法

题目四个关注点：**写得实**（数值、单位、样本量、图注、结论来自材料/真实文献）、**引得对**
（每条引用真正支撑所在论断，作者/年份/期刊/DOI 准确）、**全得起来**（学科模板与任务要求的
章节、图表、参考文献、声明字段齐备，缺失显式标注）、**改得动**（成稿保留章节层级、图注编号、
引用格式，可直接编辑与逐条复核）。下面是可操作的写法与陷阱。

## 写得实：数字与事实

1. **先看 `facts.json`**：每个数字旁有 `context` 与 `locator`（`M#`/`T#`）。写数字前搜索它；
   不在其中就不写。`p = 0.003`、`n = 48`、`0.82`、`0.71`、`8 weeks`、`grant no. 2024-118` 都
   必须在材料里出现。
2. **不派生新数**：材料给 0.82 和 0.71 但没给 0.11 时，不要写差值 0.11；要写就写两组值。
   材料给 0.82 与 0.71 且另有 0.11 时可写 0.11。百分比/倍数同理；不写「约 80%」。
3. **单位/精度照抄**：0.82 不要写成 0.8；`p = 0.003` 不要写成 `p < 0.01`；"48 healthy adults"
   不要写成 "about 50"。材料给 "3.2 ± 0.4 mmol/L" 就保留 ± 与单位。
4. **样本量**：Methods 与 Results/Abstract 的 `n` 必须一致（材料通常只给一个；不要在不同章节
   换数）。
5. **图注/表题**：用材料里的图注文本或忠实概括；图号/表号与正文引用一致；表格单元值来自
   数据表（优先 `from_table`）。
6. **结论尺度**：材料是横断面/观察性/问卷 → 用 "was associated with" / "may" / "in this
   sample"；材料是随机对照/干预 → 才可用 "improved/caused"（仍按材料措辞）。材料没测的机制
   （如 "sleep architecture"）不写 "improved/drove"；可写 "was not measured"（来自限制）。

## 引得对：引用与文献

- 只引 `references.json` 里的条目：用 `[@R1]`（或 `by_key` 中的 bib key）。正文 `[@R1; @R2]`。
- 引用要**支撑它所在的那句话**：不要用 [R1] 支撑材料里没有的结果；不要把本研究结果引用给
  外部文献；背景句引用给定文献；方法/结果句一般不需要引用（除非方法来自某文献，且材料写明）。
- 不要写 References 节（assembly 自动生成）；不要写新 DOI/新作者/新年份；文献元数据以
  `references.json` 为准（BibTeX/RIS/JSON/文本列表解析结果）。如果材料没有参考文献表：
  不引用外部文献，Introduction/Discussion 只写材料内容；如案例要求 References 节，assemble
  输出空列表并在 exceptions 说明（不伪造条目）。
- claims 里 `citations` 与段落正文标记保持一致；若一条 claim 含数字，建议同时给 `numbers`
  （便于核对，但验证对所有数字一视同仁）。
- 作者-年份渲染：`citation_style=author_year` 时 assembly 按作者姓+年份渲染，并按作者排序；
  数字风格按首次出现编号。正文里不要混用手写编号，统一用 `[@R#]` 让 assembly 处理。

## 全得起来：章节与声明

- 按 `case_context.required_sections` 写齐（默认 Abstract/Introduction/Methods/Results/
  Discussion/Conclusion/References；指令提到 data availability/funding/conflicts/author
  contributions/ethics/acknowledgements 时自动加入）。标题可用别名（Materials and Methods、
  Methodology、Findings 等），验证按角色匹配。
- 声明段处理：
  - 材料有 → 忠实写一句并给 evidence；
  - 材料无 → 写 "Not reported in the provided materials."（或中文对应句）+ 在 `gaps` 登记；
  - **永远不要**编造基金号/伦理批号/利益冲突/作者贡献。
- gaps 也用于：没有样本量依据、没有图/表数据、缺某分析、缺某文献全文等。`gap_report.md` 会
  单独列出，manuscript 末尾也会提示。
- 字数：遵循 `word_limit` 与 `abstract_word_limit`；结果/方法优先写实，讨论不重复堆砌。
  低于下限可能 warning——不要为凑字数编内容。

## 改得动：可编辑性与可复核

- 段落是自然段；不把标题/表格塞进 `text`；图/表用 `draft.figures`/`draft.tables`（assembly
  渲染为 Markdown）；`manuscript.md` 可直接改，`manuscript.docx` 可进 Word。
- 每个段落 `evidence` + 可选 `claims` 让作者逐条复核；`evidence_map.json` 列出每个数字对应的
  材料事实/定位；`preserved_facts.json` 列出用到的数字与参考文献。
- 不要写 HTML/CSS 或脚本片段进入稿件；不要用模型自造的表头/图例。
- 完成标准（对照题目）：数值/单位/样本量/图注/结论来自材料与真实文献；引用真正支撑论断且
  元数据准确；章节/图表/参考文献/声明齐备；缺失显式标注；成稿保留章节层级、图注编号与引用
  格式，可直接修改与复核。

## 各章节写法

| 章节 | 写什么（只来自材料） | 常见错误 |
|---|---|---|
| Title | 对象/设计/结局；不用材料没有的宣称 | 夸大因果或范围 |
| Abstract | 背景一句（有引文则引）→ 目的 → 设计/样本 → 主结果（带 p/n）→ 一句限制/结论 | 引入 Results 没有的数字；写 "prove"；太长 |
| Introduction | 研究问题/假设；给定文献中的背景与空白（[@R#]）；本研究目的（末段） | 用材料没有的背景事实；堆文献综述；没写目的 |
| Methods | 设计/对象/样本量/条件/测量/分析（按材料） | 写材料没说的随机化/伦理/统计方法；样本量与结果不一致 |
| Results | 每个主张 1–2 句 + 数字/表/图引用；只报结果不解释 | 无 p 的 "significant"；把相关写因果；数字抄错 |
| Discussion | 主要发现（关联措辞）→ 与给定文献一致/不同 → 机制仅当材料写明 → 限制（来自材料）→ 含义 | 过度外推；把没测的机制写成结论；重复整段 Results |
| Conclusion | 1 段；本样本内的结论 + 限制/下一步（若材料给） | 新数字；绝对化；超出研究范围 |
| 声明 | 数据可用性/基金/利益冲突/作者贡献/伦理：材料有就写，没有就 gap | 编造编号；占位符；留空不说明 |

## 常见编造陷阱（会被门禁拦住）

- 新数字：`0.99`、`30%`、`0.11`（材料未给）→ V11。
- 新引用：`[@R99]`、bib key 不在 `by_key`；新 DOI `10.9999/...` → V09。
- 新图/表：正文提 `Fig. 3`/`Table 2` 但未声明 → V12；表单元值材料没有 → V12。
- 新声明：基金号/伦理批号/作者贡献材料没有 → 无 evidence 或与材料冲突；缺失应 gap。
- 整段假 claim：`claims.text` 不是段落逐字子串 → V08。
- 摘要/结论新数字：V13。
- 占位符：TODO/TBD/lorem/[citation needed] → V03。
- 段落没有证据：V06。
