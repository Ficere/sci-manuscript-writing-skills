# 工作流与数据流（reference）

> 入口：`SKILL.md`。本文件给出完整步骤、命令、状态机与异常处置，供复核与二次开发。

## 1. 数据流

```
/input/case.json ─┐
/input/task.md    ├─ import_work.py ── work/ir.json（不可变：块+偏移+target_map）
working chapters ─┤                    work/source_blocks.json（SRC:…#S####）
source material ──┘                    work/receipts/import_receipt.json
                                          │
Agent 读目标+相关章节+来源 ── work/consistency_review.json
Agent 写注释 ──────────────── work/proposals.json ── track.py propose
                                                      │（逐字 quote / 数字 / context 校验）
                              track.py accept|reject ─┼─ decisions.jsonl + versions.json + state.json
versioning.py diff|rollback|reapply|verify ───────────┘（新版本 + hash 复现校验）
faults.py（sandbox 副本）── work/fault_injections.json
export.py ── /app/output/* + result.json ── validate.py 门禁
```

## 2. 状态机

- Proposal：`proposed` → `accepted` | `rejected`；`rejected` 经 `--reconsider` 可再接受；
  `accepted` 不可 reject（用 rollback/reject 替代路径）。同一 `change_id` 一旦被决定即
  **不可修改**（创建新 id）；未决定的提议可重提覆盖。
- Version：`v1` = 导入基线（无注释）；每次 `accept` 生成新版本；`reject` 不生成版本；
  `rollback --to V` 生成新版本（内容 = V，hash 校验）；`reapply --from V` 生成新版本
  （接受集 = V，必须逐字节复现 V 的 `content_sha256`）。
- 每个版本记录：`version, parent, op, change_id, accepted[], content_sha256, created_at,
  reason, verified_against_source`。`state.json` 的 `accepted` 必须与当前版本一致。

## 3. 命令

```bash
python3 scripts/import_work.py --input /input --work /app/work [--manuscript F] [--source F]
python3 scripts/track.py propose --work /app/work --changes /app/work/proposals.json
python3 scripts/track.py accept  --work /app/work --change E01 --reason "..."
python3 scripts/track.py reject  --work /app/work --change E02 --reason "..."
python3 scripts/track.py status  --work /app/work
python3 scripts/versioning.py list|verify --work /app/work
python3 scripts/versioning.py diff --work /app/work --from 1 --to 4 --out /app/work/version_diff_1_4.md
python3 scripts/versioning.py rollback --work /app/work --to 1 --reason "..."
python3 scripts/versioning.py reapply  --work /app/work --from 4 --reason "..."
python3 scripts/faults.py --work /app/work
python3 scripts/export.py --work /app/work --outputs /app/output
python3 scripts/validate.py --work /app/work --outputs /app/output --strict
```

## 4. 错误码（真实、可复核）

| 错误码 | 触发 | 状态是否改变 |
|---|---|---|
| `E_UNKNOWN_CHANGE` | 接受/拒绝/重提从未提议的 change id | 否 |
| `E_ALREADY_ACCEPTED` / `E_ALREADY_REJECTED` | 重复接受/拒绝 | 否 |
| `E_REJECTED_NEEDS_RECONSIDER` | 接受被拒项但未 `--reconsider` | 否 |
| `E_ACCEPTED_CANNOT_REJECT` | 拒绝已接受项（应使用 rollback） | 否 |
| `E_TARGET_ALREADY_ANNOTATED` | 同一目标第二条被接受注释 | 否 |
| `E_PROPOSAL_INVALID` | 提议校验失败（quote 非逐字、数字支持不足、缺 context 等） | 否 |
| `E_VERSION_NOT_FOUND` / `E_NOTHING_TO_ROLLBACK` / `E_NOTHING_TO_REAPPLY` | 版本不存在/无变化 | 否 |
| `E_ROLLBACK_HASH_MISMATCH` / `E_REAPPLY_HASH_MISMATCH` | 重渲染与记录 hash 不一致 | 否 |
| `E_CHANGE_IMMUTABLE`（propose 报 `already decided and immutable`） | 修改已决定的提议 | 否 |

`faults.py` 在 `work/_fault_sandbox` 中真实调用 CLI 触发上述错误，并记录每次的
`state_digest_before/after`；真实 `work` 仅被读取并在前后比对 hash。诊断文件
`proposal_errors.json` 与 `_fault_sandbox/` 不计入状态。

## 5. 容错要点

- `import_work.py` 自动识别 role（manuscript/source/workorder）：优先显式 `--manuscript` /
  `--source`；没有目标命中且文件名无提示时把长文本当来源；把 `task.md`/`case.json`
  排除。解析失败或歧义会在 `ir.discovery.notes` 与终端输出。
- 稿件块切分：heading/table/formula/code 各自成块，注释只插在目标段落块之后，不插入
  表格/公式/标题内部。
- 转换型输入（DOCX/HTML）在 `ir.manuscript.files[].converted=true` 标注；输出保留原件
  副本与转换后的 Markdown 章节；`preserved_facts.json` 记录转换。
- 如果 `output_contract` 有额外字段，`export.py` 会生成 `contract_extra/<key>.json`
  并在 `result.json` 中索引，保证每个字段都有可打开的路径。
