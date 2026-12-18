# 注释写作规则与反例（reference）

> 目标：`organizer_edit_workorder.task` 要求在每个目标段落“add one substantive
> source-grounded editorial annotation … explaining a scientific condition, limitation, or
> traceable clarification. Preserve original paragraph text, tables, formulas, citations,
> headings and all unrequested blocks. Use exact source quotations and state uncertainties.”

## 1. 一条合格注释的骨架

2–4 句，建议结构（可按目标调整）：

1. **承接并限定**：用目标的原术语复述它声称的内容（不改数字/单位），指出它在什么条件下成立；
2. **来源依据**：引出 `source_evidence` 中的逐字条件/定义/局限/冲突（行文可用“the supplied
   source states …”，具体引文放在注释块的 Evidence 行）；
3. **边界与不确定性**：说明材料未覆盖什么、哪里与来源冲突、为何需要作者确认；明确这是
   编辑注释而非原文的一部分；
4. **不越过证据**：不推断新机理、不补实验、不静默修正单位或术语。

分类选择：

| classification | 何时用 |
|---|---|
| `scientific_condition` | 目标报告了数值/方法/结果，来源给出适用条件、测量条件、定义或假设 |
| `limitation` | 目标或来源明确边界（温度/样本量/时间窗/统计假设），注释把边界对齐并说明不外推 |
| `traceable_clarification` | 需要澄清术语、引用锚点、缩写、编号或来源陈述的可追溯指向 |

## 2. 逐项检查（提交前自问）

- [ ] 目标段落与**相关定义/方法/结果**都读了吗？`context_check` 是否指到非目标块并说明检查内容？
- [ ] 引用的句子是否逐字在来源块里（不是凭记忆改写）？locator 是否正确？
- [ ] 注释里的每个数字是否都出现在目标块或所引证据/交叉核对块里？
- [ ] 来源没写的，是否写成“not stated / not established in the supplied material”而不是编造？
- [ ] 是否用了原术语和原单位？发现术语/单位不一致是否保留原样并写进注释与 `unresolved`？
- [ ] 是否明确是编辑注释（“This editorial note …”），不是替作者重写原文？
- [ ] 是否有多个候选只接受一个？拒绝的写清理由？
- [ ] `certainty` 与 `uncertainty_note`/`unresolved` 是否一致？`conflict` 是否进入人工确认？

## 3. 反例（自检会拒绝或门禁会拦截）

| 反例 | 为什么不行 | 校验结果 |
|---|---|---|
| 注释写“该值 99% 与文献一致”但来源无 99% | 新增材料外数字 | 数字守卫报错（或要求 uncertain+说明） |
| quote 写成“the enzyme kept about 82% activity …” | 非逐字引用 | `not found verbatim`，提议失败 |
| 注释为空泛“This paragraph is important.” | 无科学内容/无来源 | 长度/分类/basis 校验失败 + 评分低 |
| 直接改写原段落、删改数字 | 破坏原文保真 | 导出后“去掉标记块 == 原稿”失败 |
| 把表格/公式/标题当目标插入注释 | 破坏结构/编号 | 应映射到正文段落或标未完成 |
| 注释替作者“修正”单位/术语 | 静默纠正来源 | 违反 source_fidelity；应写冲突/未解决 |
| `context_check` 只填目标块自己 | 机械盘点 | 校验报错“must not only repeat the target block” |
| `source_conflicts` 全写 resolved 但 note 说“buffer 不同未解决” | 自相矛盾 | 门禁检查 resolution/note；评分会质疑 |
| 三个目标只做两个 | 完整性缺失 | 导出 `partial` + `unresolved` 列出；门禁严格模式失败 |

## 4. 示例（合成，非正式案例）

目标（合成）：`In our assay the enzyme retained 82% residual activity after 30 min at 40 °C,
whereas the same preparation retained 64% activity at 50 °C [1].`

来源（合成）：`Residual activity was defined as the fraction of initial catalytic rate
remaining after incubation.` / `Samples were quenched on ice before the colorimetric readout.`

合格注释：

> The reported residual activity values are conditional on the assay definition used in this
> work: residual activity is the fraction of initial catalytic rate remaining after
> incubation, and samples were quenched on ice before the colorimetric readout. This
> editorial note does not alter the original 82% and 64% values; it records the measurement
> conditions needed to compare them with other studies.

`classification=scientific_condition`、`certainty=supported`、`unresolved=none`；
`source_evidence` 两条逐字 quote；`context_check` 指向 §2 定义块与来源定义段。

不确定示例（目标涉及冲突）：

> The Table 1 readout conditions should be read together with the source's unresolved
> discrepancy: earlier reports describe a 45 °C half-life of 12 min, whereas these data imply
> a longer half-life at 40 °C, which the source attributes to different buffer compositions.
> This note is marked uncertain because the supplied material does not settle this conflict.

`certainty=uncertain`、`uncertainty_note=…`、`unresolved=…`；`source_conflicts` 中
`resolution=unresolved` 并进入 `change_log.human_confirmations`。
