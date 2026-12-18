# 质量清单（对照评分维度）

| 维度 | 评分点 | 本 Skill 的落点 | 复核方式 |
|---|---|---|---|
| 实际效果·任务完成度 | 端到端“接收稿件—按指令修改—保留修订—导出可编辑文档” | import → 一致性审查 → 逐字注释 → accept/reject → rollback/reapply → 导出/预览 | `SKILL.md` Step 0–8；`selfcheck.py` 74 项 |
| 实际效果·结果正确性 | 修改在事实、术语、引用/交叉引用、格式语义上正确 | 逐字 quote 校验、数字守卫、术语/引用锚点/条件/冲突审查、源保真规则 | `propose` 校验、`validate.py` |
| 实际效果·完整性 | 覆盖全部目标与文档要素（正文/表/公式/题注/引用/标题） | target_map 全覆盖；原文保真；未覆盖目标显式列 `unresolved` 并 `partial` | `validate_outputs` |
| 实际效果·可核验性 | 原稿、指令、逐条改动、依据、导出版本留痕 | `original/`、`annotations.json`、`evidence_map.json`、`change_log.json`、`version_history.json`、`edit_receipts.json`、`diff_report.md`、`fault_injections.json` | 独立重算 hash/quote/渲染 |
| 使用增益·质量/效率 | 减少手工改稿、逐条补修订、手修引用、反复导出与版本比对 | 一条命令导入+映射；逐条状态机；`diff/rollback/reapply` 自动 hash 校验；`export` 一次生成全部产物与门禁 | 同输入重复运行结果确定（渲染确定性、hash 可复现） |
| 使用增益·可验证性 | 同稿/同指令/同导出设置下可对照 | 流程固定、脚本可复跑；合成案例端到端自检；自检不冒充平台对照 | `selfcheck.py` 输出；平台做基础 Agent/Skill 对照 |
| 创新增益·新增能力 | 修订级粒度控制、引用域/样式保真导出 | 标记块插入 + 字节级保真断言；JSON 结构化注释；版本操作 hash 复现；受控故障注入证明异常安全 | 设计见 `export_and_receipts.md` |
| 创新增益·方法改进 | 注释锚定与导出校验方法 | 逐字 `source_evidence` + 非目标 `context_check` + 数字守卫 + 一致性审查四段；未解决冲突进入人工确认 | 负例：非逐字、发明数字、未知目标、重复目标、篡改原稿均被拦截 |
| 创新增益·证据 | 证明价值与边界 | 展示哪些错误会被拦截、哪些冲突被保留而不是静默修正；限制见 `uncertainties.json` | 自检负例列表 |
| 可靠体验·调用/易用 | 被正确触发、按说明完成一次“给稿+指令→拿回带修订文档” | 中英文 description 触发词；Step 0–8 可复制命令；每步输入/输出明确 | `SKILL.md` |
| 可靠体验·稳定 | 不同稿件类型/重复运行持续可用 | Markdown/TXT/JSON/DOCX/HTML 输入；确定性渲染；仅标准库；无网络依赖 | `selfcheck`（md）+ JSON 冒烟 |
| 可靠体验·异常 | 损坏/加密/样式无法识别/引用库缺失/导出失败/指令冲突 | 非逐字 quote 提示最近块；未映射目标提示候选；目标无依据时不硬写；PDF 无文本层时诚实降级；故障注入验证状态不变 | `faults.py`、异常表 |
| 生态贡献·文档 | 说明/依赖/配置/示例/范围/限制/维护 | `SKILL.md`、`reference/` 4 篇、`templates/` 2 个、`examples/`（合成输入/输出 + 标注示例） | 文件清单 |
| 生态贡献·可复用 | 模板、脚本、检查表能否复用 | 参数化 `--input/--work/--outputs`；`output_contract` 任意字段；`target_map` 可手工纠正；无案例硬编码 | README/示例 |
| 生态贡献·分享 | 可分享的修订范式与经验 | 注释规则与反例、故障注入表、保真断言、版本操作不变量 | `reference/` |
| GitHub 公开链接 | 5 分 | `GITHUB_URL.txt` 指向公开仓库目录 | 未登录可打开 |

## 提交前自查

```bash
python3 scripts/selfcheck.py --work /tmp/edit-selfcheck      # RESULT: PASS (74/74)
python3 scripts/validate.py --work /app/work --outputs /app/output --strict
# 检查 outputs 无二进制、无凭据；result.json 的 status 与实际情况一致
```
