# Examples — synthetic self-check case (NOT a hidden/organizer case)

These files are **self-made** for local verification. They are not the platform's 3 fixed
cases and must not be presented as formal results.

- `synthetic_case/` — a synthetic manuscript (`manuscript/working_chapters.md`, 3 target
  paragraphs + heading/table/formula/citations), a synthetic source (`source/paper.txt`),
  `case.json` (workorder targets `SYNTH-P002/P004/P007`, output_contract), `task.md`,
  and the `proposals.json` / `consistency_review.json` that the workflow validated.
- `example_output/` — the complete output of `export.py` on that synthetic case:
  revised/original manuscripts, annotations, evidence map, preserved facts, change log,
  version history, diff report, preview.html, fault_injections.json, result.json.

Reproduce end to end:

```bash
python3 scripts/selfcheck.py --work /tmp/edit-selfcheck
# RESULT: PASS (74/74 checks)
```

The self-check covers: import + target mapping + receipt; consistency review; proposal
validation (with negative cases: non-verbatim quote, invented number, unknown target);
accept/reject state machine; version diff; rollback to v1; reapply from v4 (content hash
byte-identical); 11 controlled fault injections with unchanged state; export gate with
byte-level preservation; tampered-output rejection; non-verbatim review rejection; missing
fault-record rejection; export refusal on broken accepted evidence.
