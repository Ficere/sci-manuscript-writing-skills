# 质量自检清单（对应评分维度）

## 实际效果（40）
- [ ] 交付可直接提交的**修订稿 + 逐条回复信 + 修改定位 + 证据清单 + 版本台账**（不是评语或复述）。
- [ ] 每条意见的每个子要求都有明确处理结论（accepted / partially / rejected / clarified / not_applicable），
      无遗漏、无"笼统致谢"。
- [ ] 回复中"已修改"与修改稿真实一致：每个 accepted/partially_accepted 都有已应用 edit 且在修改稿可定位。
- [ ] 事实/数字/引用与基线一致；有意修改有 `facts_exception` 依据；不新增材料外事实。
- [ ] 修改稿定位可独立核对：paragraph id、章节、行号、原文片段（change_map.json/md）。
- [ ] 未到位证据（补实验/数据/文献/重分析）有登记或明确说明为什么不能做；不冒称已补做。

## 使用增益（25）
- [ ] 同一基线/意见/工具下可重复运行（确定性：同 edits ⇒ 同修改稿 sha）。
- [ ] 减少逐条比对、手找行号、重写语气、抄写定位的工作：脚本给出 outline、ids、anchors、diff。
- [ ] 修改稿逐字保留未涉及文本（span-based edits），便于审阅；change_map 给 before→after。
- [ ] 多轮返修可累加 ledger 并追踪上一轮承诺是否仍在修改稿中。

## 创新增益（15）
- [ ] "意见→子要求→edit→修订稿锚点→回复"的可验证链条（不是口头声明）。
- [ ] 结构化编辑清单（唯一性/歧义/重叠检查 + 失败即报错）替代整篇重写。
- [ ] 数字/单位/引用的保真台账 + facts_exception 机制，防止返修时悄悄改数字。
- [ ] 证据台账状态机（provided/partial/planned/not_available + cannot_do_reason）与覆盖校验。
- [ ] 多轮版本台账与上轮承诺追踪。

## 可靠体验（10）
- [ ] `probe_env` 先跑；缺 docx/PDF 提取器有说明。
- [ ] 异常有明确报错与修复路径：find 找不到/歧义、目标不存在、重叠、未覆盖、无 edit、证据缺失、
      anchor 不在修改稿、数字未解释。
- [ ] 空意见/摘要截断/意见冲突/无法补实验/缺编号/稿件超长：有处置与如实标注。
- [ ] 资源纯文本、小、无网络；≤50 文件/≤2MB。

## 生态贡献（10）
- [ ] SKILL.md 写清触发、不变量、Step 0–6 命令、三套 schema、异常处理、边界。
- [ ] reference/ 给编辑清单、回复/证据 schema、意见分类法、质量清单；templates/ 可直接改。
- [ ] examples/ 合成输入 + 纯文本示例输出；selfcheck 25 项可复跑。
- [ ] GitHub 公开链接（`GITHUB_URL.txt`）未登录可打开。
