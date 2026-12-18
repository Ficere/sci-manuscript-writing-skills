# Example output (synthetic revision exercise — NOT an evaluation case)

Produced from `../synthetic_case/input/` with the hand-authored `edits.json`
(9 edits), `responses.json` (6 responses covering 11 sub-requirements) and
`evidence.json` (4 items):

| file | what it is |
|---|---|
| `revised_manuscript.md` | editable revised manuscript; unrelated baseline text preserved byte-for-byte |
| `response_letter.md` | point-by-point draft: comment quote, parsed sub-requirements, decision + tone, edits with revised anchors, evidence, limitations, scope note |
| `change_map.json` / `change_map.md` | per-edit baseline → revised locations (paragraph id, section, line range, quote) + paragraph diff |
| `edit_results.json` | applied/failed edit list with anchor verification |
| `edit_manifest.json` | the authored edit manifest (baseline-relative ops) |
| `comments_parsed.json` / `responses.json` / `evidence.json` | machine-readable comment parse, responses, evidence register |
| `evidence_checklist.md` | evidence register + every evidence-needing sub-requirement with resolution |
| `preserved_facts.json` | number/unit/citation preservation ledger (14/14 baseline numeric keys retained) |
| `changes.md` | human-readable change log + open items + honest limits |
| `version_ledger.json` | baseline/revised hashes, edit anchors, round record |
| `result.json` | `case_id` + every `output_contract` field (`deliverable`, `preserved_facts`, `evidence_map`, `change_log`) + checks |

All paths in the JSON refer to `/app/output` and `/app/work` (runtime locations).
Run the 25-check self-test with:

```bash
python3 ../../scripts/selfcheck.py --work /tmp/revision_selfcheck
```
