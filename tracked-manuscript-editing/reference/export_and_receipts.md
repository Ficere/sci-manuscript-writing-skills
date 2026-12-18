# 导出物、版本与故障注入记录（reference）

## 1. /app/output 目录

| 文件 | 内容 |
|---|---|
| `original/<input chapter>` | 与输入**逐字节一致**的原始稿件副本（DOCX/PDF 等二进制原件也在此；运行时产物可用二进制） |
| `revised/<chapter path>` | 可编辑修订章节；文本稿件只在目标段落之后多出 `<!-- EDITORIAL-ANNOTATION:BEGIN id=… target=… --> … <!-- EDITORIAL-ANNOTATION:END id=… -->` 块；JSON 稿件在目标对象新增 `editorial_annotations` + 顶层 `editorial_metadata` |
| `revised_manuscript.md` / `.json` | 合并后的可编辑修订稿（`output_contract` 的 deliverable 默认指向它） |
| `original_manuscript.md` | 合并的原始参照稿（文本稿件） |
| `annotations.json` | 每条接受注释的全文、分类、certainty、basis、证据、交叉核对与 proposal hash |
| `evidence_map.json` | 目标 → 注释 → 逐字证据/交叉核对/来源块（含未覆盖目标列表） |
| `preserved_facts.json` | 保真契约、文件 sha256、保真结论、术语/引用锚点/科学条件/来源冲突、未解决项 |
| `consistency_review.json` | Agent 写的一致性审查（原样导出） |
| `change_log.json` | 所有提议（accepted/rejected/proposed）、逐条决策（含 before/after hash）、人工确认项、未解决项、版本摘要 |
| `version_history.json` | 全部版本（op/parent/change/accepted/content_sha256/reason）与谱系、reapply 复现校验 |
| `edit_receipts.json` | 导入回执（输入 sha256+块数）、propose/accept/reject/rollback/reapply/export 回执 |
| `diff_report.md` | 逐目标“原文（未变）→ 插入注释 → 证据/确定性”；版本谱系表 |
| `uncertainties.json` | 不确定注释、未解决冲突、未完成目标、局限 |
| `fault_injections.json` | 受控非法操作记录（错误码、命中、状态 hash 前后不变、real state 不变） |
| `preview.html` | 自包含 HTML 预览：原文 + 明显区分的编辑注释卡片（真实导出预览） |
| `result.json` | `case_id` + 每个 `output_contract` 字段 + status/summary/deliverables/sources/uncertainty/limitations/run |

## 2. 版本操作与不变量

- `accept` 生成新版本：`content_sha256 = sha256(sorted(path:sha256(rendered)))`；旧版本保留。
- `reject`：不改内容、不生成版本，但追加决策与理由（`version_before == version_after`）。
- `rollback --to V`：新版本内容必须复现 V 的 hash（否则 `E_ROLLBACK_HASH_MISMATCH`）。
- `reapply --from V`：新版本必须逐字节复现 V 的 hash（否则 `E_REAPPLY_HASH_MISMATCH`），
  并标 `verified_against_source: true`。
- `verify`：重新渲染每个版本并比对记录 hash；`state.json` 的 accepted 集必须等于当前版本。
- 自检中的顺序：v1 导入 → v2 接受 E01 → v3 接受 E03 → v4 接受 E04 → v5 回滚到 v1 →
  v6 从 v4 重放（hash == v4）。

## 3. 故障注入表（faults.py，sandbox 副本，真实执行）

| id | 非法操作 | 预期错误 |
|---|---|---|
| F01 | 接受从未提议的 change | `E_UNKNOWN_CHANGE` |
| F02 | 重复接受已接受项 | `E_ALREADY_ACCEPTED` |
| F03 | 拒绝已接受项 | `E_ACCEPTED_CANNOT_REJECT` |
| F04 | 回滚到不存在的版本 | `E_VERSION_NOT_FOUND` |
| F05 | 重放当前版本 | `E_NOTHING_TO_REAPPLY` |
| F06 | 提议中 quote 非逐字 | `not found verbatim`（propose 失败） |
| F07 | 注释发明数字 | `introduces numbers not present` |
| F08 | 目标不在 workorder | `not in the organizer workorder` / `unmapped` |
| F09 | 同目标第二条注释被接受 | `E_TARGET_ALREADY_ANNOTATED` |
| F10 | 重复拒绝 | `E_ALREADY_REJECTED` |
| F11 | 接受被拒项但未 `--reconsider` | `E_REJECTED_NEEDS_RECONSIDER` |

每条记录 `returncode`、`error_matched`、`state_digest_before/after`、`unchanged`；报告还
比较真实 work 状态在整轮前后的 hash（`real_state_unchanged`）。诊断文件
`proposal_errors.json` 与 `_fault_sandbox/` 不属于业务状态。若 `faults.py` 未运行，
`export.py` 会自动运行；`validate.py` 要求记录存在且 `status=pass`。

## 4. 保真断言（validate.py）

1. `original/<file>` 与输入字节相同；
2. 文本章节：`strip_annotations(revised) == original_text`；注释标记 id 集合 == 已接受集合，
   且 marker 的 target 与提议一致；
3. JSON 章节：递归比较只允许出现 `$.editorial_metadata` 与目标对象上的
   `editorial_annotations`；其他键/值/长度不得变化；
4. 每条证据 quote 在来源块逐字命中；`context_check` 非目标；
5. `consistency_review` 覆盖所有目标、逐字证据、未解决冲突有 note；
6. `result.json` 契约字段齐全且对应文件存在；`change_log`/`version_history` 计数与工作
   状态一致。
