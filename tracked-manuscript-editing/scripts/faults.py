#!/usr/bin/env python3
"""Deliberate fault-injection harness: real controlled invalid operations must raise
structured errors and leave the manuscript state byte-identical.

Runs in an isolated sandbox copy (work/_fault_sandbox) so the real work state is only
read.  Writes work/fault_injections.json with, for every fault:
  operation, expected_error, returncode, error_matched, state_hash_before/after,
  unchanged=true, deliberate=true.
The real work state hash is also checked before/after the whole run.

Usage: python3 faults.py --work /app/work
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import mslib as M
import tracklib as T

SCRIPTS = Path(__file__).resolve().parent
STATE_FILES = ["proposals.json", "proposal_store.json", "state.json", "versions.json", "decisions.jsonl"]


def now():
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def state_hash(work: Path) -> dict:
    h = {}
    for f in STATE_FILES:
        p = work / f
        h[f] = M.sha256_bytes(p.read_bytes()) if p.exists() else None
    digest = M.sha256_text(json.dumps(h, sort_keys=True))
    return {"files": h, "digest": digest}


def setup_sandbox(work: Path):
    sb = work / "_fault_sandbox"
    if sb.exists():
        shutil.rmtree(sb)
    sb.mkdir(parents=True)
    for f in STATE_FILES + ["ir.json", "source_blocks.json", "target_map.json"]:
        p = work / f
        if p.exists():
            shutil.copy2(p, sb / f)
    if (work / "chapters").exists():
        shutil.copytree(work / "chapters", sb / "chapters")
    return sb


def run(cmd):
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1")
    p = subprocess.run([sys.executable, *cmd], capture_output=True, text=True, env=env, timeout=120)
    return p.returncode, (p.stdout or "") + (p.stderr or "")


def valid_fault_proposal(ir, src_blocks, target, cid):
    """Build a schema-valid proposal from existing material for fault experiments."""
    blocks = ir.get("blocks", [])
    target_block_id = ir.get("target_map", {}).get(target)
    tblock = next((b for b in blocks if b["block_id"] == target_block_id), None)
    if not src_blocks and not blocks:
        return None
    if src_blocks:
        ev = {"locator": src_blocks[0]["locator"], "quote": src_blocks[0]["text"][:120].strip()}
    else:
        b = next((x for x in blocks if x["block_id"] != target_block_id), blocks[0])
        ev = {"locator": "MS:" + b["block_id"], "quote": b["text"][:80].strip()}
    if len(ev["quote"]) < 8:
        ev["quote"] = (src_blocks[0]["text"] if src_blocks else tblock["text"][:120]).strip()
    ctx = []
    for b in blocks:
        if b["block_id"] != target_block_id:
            ctx.append("MS:" + b["block_id"])
            break
    if not ctx and src_blocks:
        ctx = [src_blocks[0]["locator"]]
    if not ctx:
        return None
    return {
        "change_id": cid,
        "target_id": target,
        "action": "annotate",
        "annotation": ("This controlled fault-injection draft asks whether the editorial note "
                       "properly preserves the original claim and states the boundary of the supplied "
                       "evidence without adding unsupported claims."),
        "classification": "limitation",
        "basis": "fault-injection harness draft built only from supplied material",
        "certainty": "supported",
        "unresolved": "none",
        "source_evidence": [ev],
        "context_check": {"locators": ctx,
                          "reason": "fault-injection harness cross-check against a related chapter block"},
    }


def execute(work: Path, sb: Path, fid, label, argv, expected, results, actor="agent"):
    before = state_hash(sb)
    rc, out = run(argv)
    after = state_hash(sb)
    tail = " | ".join([ln.strip() for ln in out.strip().splitlines()[-3:] if ln.strip()])
    matched = bool(re.search(expected, out))
    results.append({
        "fault_id": fid, "label": label, "deliberate": True, "sandbox": True,
        "command": " ".join(str(a) for a in argv[2:]),
        "expected_error": expected, "returncode": rc, "error_matched": matched,
        "state_digest_before": before["digest"], "state_digest_after": after["digest"],
        "unchanged": before["digest"] == after["digest"],
        "output_tail": tail[-400:],
    })
    print(f"  {fid}: rc={rc} matched={matched} unchanged={before['digest'] == after['digest']} :: {tail[-160:]}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--work", default="/app/work")
    args = ap.parse_args()
    work = Path(args.work)
    ir, src, proposals, store, state, versions, decisions = T.load_work(work)
    state, versions = T.ensure_state(work, ir, store, src)
    real_before = state_hash(work)
    sb = setup_sandbox(work)
    results, skipped = [], []

    accepted = state.get("accepted", [])
    rejected = state.get("rejected", [])
    targets = ir.get("targets", [])
    target0 = targets[0] if targets else None

    # 1 unknown change id
    execute(work, sb, "F01-unknown-change", "accept a change id that was never proposed",
            [str(SCRIPTS / "track.py"), "accept", "--work", str(sb), "--change", "FAULT-NO-SUCH-CHANGE"],
            r"E_UNKNOWN_CHANGE", results)

    # 2 double accept
    if accepted:
        execute(work, sb, "F02-double-accept", "accept an already accepted change",
                [str(SCRIPTS / "track.py"), "accept", "--work", str(sb), "--change", accepted[0]],
                r"E_ALREADY_ACCEPTED", results)
    else:
        skipped.append({"fault_id": "F02-double-accept", "reason": "no accepted change yet"})

    # 3 reject an accepted change
    if accepted:
        execute(work, sb, "F03-reject-accepted", "reject an already accepted change",
                [str(SCRIPTS / "track.py"), "reject", "--work", str(sb), "--change", accepted[0],
                 "--reason", "fault injection: reject accepted"],
                r"E_ACCEPTED_CANNOT_REJECT", results)
    else:
        skipped.append({"fault_id": "F03-reject-accepted", "reason": "no accepted change yet"})

    # 4 rollback to a missing version
    execute(work, sb, "F04-rollback-missing", "rollback to a version that does not exist",
            [str(SCRIPTS / "versioning.py"), "rollback", "--work", str(sb), "--to", "9999",
             "--reason", "fault injection"],
            r"E_VERSION_NOT_FOUND", results)

    # 5 reapply the current version (no-op rejected)
    cur = versions[-1]["version"]
    execute(work, sb, "F05-reapply-noop", "reapply the version that is already current",
            [str(SCRIPTS / "versioning.py"), "reapply", "--work", str(sb), "--from", str(cur),
             "--reason", "fault injection"],
            r"E_NOTHING_TO_REAPPLY", results)

    # 6 propose with a non-verbatim quote
    if target0:
        bad = valid_fault_proposal(ir, src, target0, "FAULT-BAD-QUOTE")
        if bad:
            bad["source_evidence"][0]["quote"] = "This sentence was deliberately altered and never appears in the source material."
            p = sb / "_fault_changes_bad_quote.json"
            M.write_json(p, [bad])
            execute(work, sb, "F06-bad-quote", "propose a quote that is not verbatim in the cited block",
                    [str(SCRIPTS / "track.py"), "propose", "--work", str(sb), "--changes", str(p)],
                    r"not found verbatim", results)

        # 7 propose with an invented number
        inv = valid_fault_proposal(ir, src, target0, "FAULT-INVENTED-NUMBER")
        if inv:
            inv["annotation"] = inv["annotation"] + " This adds a value of 98765 units that appears in no supplied source."
            p = sb / "_fault_changes_number.json"
            M.write_json(p, [inv])
            execute(work, sb, "F07-invented-number", "propose an annotation containing an unsupported number",
                    [str(SCRIPTS / "track.py"), "propose", "--work", str(sb), "--changes", str(p)],
                    r"introduces numbers not present", results)

        # 8 unknown target id
        unk = valid_fault_proposal(ir, src, target0, "FAULT-UNKNOWN-TARGET")
        if unk:
            unk["target_id"] = "FAULT-TARGET-ZZZ"
            p = sb / "_fault_changes_target.json"
            M.write_json(p, [unk])
            execute(work, sb, "F08-unknown-target", "propose against a target id outside the workorder",
                    [str(SCRIPTS / "track.py"), "propose", "--work", str(sb), "--changes", str(p)],
                    r"not in the organizer workorder|unmapped", results)

        # 9 accept a second annotation on an already-annotated target
        if accepted:
            first_target = next((store[c]["proposal"]["target_id"] for c in accepted if c in store), None)
            dup = valid_fault_proposal(ir, src, first_target, "FAULT-DUPLICATE-TARGET") if first_target else None
            if dup:
                p = sb / "_fault_changes_duplicate.json"
                M.write_json(p, [dup])
                rc, out = run([str(SCRIPTS / "track.py"), "propose", "--work", str(sb), "--changes", str(p)])
                if rc == 0:
                    execute(work, sb, "F09-duplicate-target",
                            "accept a second annotation on a target that already has an accepted one",
                            [str(SCRIPTS / "track.py"), "accept", "--work", str(sb), "--change", dup["change_id"]],
                            r"E_TARGET_ALREADY_ANNOTATED", results)
                else:
                    skipped.append({"fault_id": "F09-duplicate-target",
                                    "reason": "sandbox draft proposal was rejected: " + out.strip()[-120:]})

    # 10 reject a change that was already rejected (sandbox-only draft)
    if target0:
        rej = valid_fault_proposal(ir, src, target0, "FAULT-REJECT-TWICE")
        if rej:
            p = sb / "_fault_changes_reject.json"
            M.write_json(p, [rej])
            rc, out = run([str(SCRIPTS / "track.py"), "propose", "--work", str(sb), "--changes", str(p)])
            if rc == 0:
                run([str(SCRIPTS / "track.py"), "reject", "--work", str(sb), "--change", rej["change_id"],
                     "--reason", "fault injection: first deliberate rejection"])
                execute(work, sb, "F10-double-reject", "reject a change that is already rejected",
                        [str(SCRIPTS / "track.py"), "reject", "--work", str(sb), "--change", rej["change_id"],
                         "--reason", "fault injection: second rejection"],
                        r"E_ALREADY_REJECTED", results)
                # 11 reject then accept without --reconsider
                # (the change is still rejected in the sandbox)
                execute(work, sb, "F11-reconsider-required", "accept a rejected change without --reconsider",
                        [str(SCRIPTS / "track.py"), "accept", "--work", str(sb), "--change", rej["change_id"]],
                        r"E_REJECTED_NEEDS_RECONSIDER", results)

    real_after = state_hash(work)
    ok = all(r["error_matched"] and r["unchanged"] for r in results) and len(results) >= 5 and \
        real_before["digest"] == real_after["digest"]
    report = {
        "schema": "fault-injections/v1",
        "generated_at": now(),
        "purpose": "Deliberate invalid operations on an isolated sandbox copy; they are labelled fault "
                   "injections, not remote platform failures. Real work state was only read.",
        "sandbox": str(sb),
        "real_state_digest_before": real_before["digest"],
        "real_state_digest_after": real_after["digest"],
        "real_state_unchanged": real_before["digest"] == real_after["digest"],
        "faults_executed": len(results),
        "faults_skipped": skipped,
        "all_errors_matched": all(r["error_matched"] for r in results),
        "all_states_unchanged": all(r["unchanged"] for r in results),
        "faults": results,
        "status": "pass" if ok else "fail",
    }
    M.write_json(work / "fault_injections.json", report)
    print(f"FAULTS {'PASS' if ok else 'FAIL'}: executed={len(results)} skipped={len(skipped)} "
          f"errors_matched={report['all_errors_matched']} states_unchanged={report['all_states_unchanged']} "
          f"real_state_unchanged={report['real_state_unchanged']}")
    sys.exit(0 if ok else 2)


if __name__ == "__main__":
    main()
