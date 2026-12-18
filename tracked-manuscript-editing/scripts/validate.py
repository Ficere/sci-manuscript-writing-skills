#!/usr/bin/env python3
"""Quality gate for the tracked-manuscript-editing workflow.

  python3 validate.py --work /app/work [--outputs /app/output] [--strict]

Validates:
  - every target has exactly one accepted annotation and passes quote/number/context checks
  - the consistency review is real (verbatim quotes, every target inspected, conflicts listed)
  - versions, decisions and proposal snapshots are consistent; content hashes re-render
  - controlled fault injections were executed and left state unchanged
  - exported artifacts preserve the original bytes (only marked annotations were inserted)
  - result.json contains case_id + every output_contract field as an existing relative path
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import mslib as M
import tracklib as T


def _err(errs, msg):
    errs.append(msg)


def validate_consistency(work: Path, ir, src_blocks, errs, warns):
    cr = M.read_json(work / "consistency_review.json")
    if not cr or not isinstance(cr, dict):
        _err(errs, "work/consistency_review.json missing: the consistency review (terminology, reference "
                    "anchors, scientific conditions, unresolved conflicts) is required by the workorder")
        return None
    src_idx = T.source_index(src_blocks)
    tmap = ir.get("target_map", {})
    targets = ir.get("targets", [])
    inspected = set(cr.get("inspection_scope", {}).get("targets", []) if isinstance(cr.get("inspection_scope"), dict) else [])

    def check_quote(entry, label, require_quote=True, uses_key=None):
        uses = []
        if uses_key and isinstance(entry.get(uses_key), list) and entry[uses_key]:
            uses = entry[uses_key]
        elif entry.get("locator") and entry.get("quote"):
            uses = [{"locator": entry["locator"], "quote": entry["quote"]}]
        if not uses:
            if require_quote:
                _err(errs, f"consistency_review {label}: needs locator+quote (verbatim evidence)")
            return
        for u in uses:
            if not isinstance(u, dict):
                _err(errs, f"consistency_review {label}: use entries must be objects")
                continue
            kind, block = T.resolve_locator(u.get("locator"), ir, src_idx)
            if not block:
                _err(errs, f"consistency_review {label}: unknown locator {u.get('locator')!r}")
                continue
            q = u.get("quote")
            if not isinstance(q, str) or len(q.strip()) < 8 or not M.find_quote(block["text"], q):
                _err(errs, f"consistency_review {label}: quote is not verbatim in {u.get('locator')}")

    for key, label, req in (("terminology", "terminology", True),
                            ("reference_anchors", "reference_anchors", True),
                            ("scientific_conditions", "scientific_conditions", True),
                            ("source_conflicts", "source_conflicts", False)):
        items = cr.get(key)
        if not isinstance(items, list):
            _err(errs, f"consistency_review.{key} must be a list")
            continue
        if key in ("terminology", "reference_anchors", "scientific_conditions") and not items:
            _err(errs, f"consistency_review.{key} is empty; the consistency scope requires real inspection")
        for i, it in enumerate(items):
            if not isinstance(it, dict):
                _err(errs, f"consistency_review.{key}[{i}] must be an object")
                continue
            lb = f"{label}[{i}]"
            if key == "terminology":
                uses_key = "uses" if isinstance(it.get("uses"), list) else None
                check_quote(it, lb, require_quote=req, uses_key=uses_key)
                if not str(it.get("term", "")).strip():
                    _err(errs, f"consistency_review {lb}: term is required")
            elif key == "reference_anchors":
                check_quote(it, lb, require_quote=req)
                if not str(it.get("label", it.get("anchor", ""))).strip():
                    _err(errs, f"consistency_review {lb}: label/anchor is required")
            elif key == "scientific_conditions":
                check_quote(it, lb, require_quote=req)
                if not str(it.get("condition", it.get("text", ""))).strip():
                    _err(errs, f"consistency_review {lb}: condition is required")
            else:
                sts = it.get("statements")
                if not isinstance(sts, list) or not sts:
                    _err(errs, f"consistency_review {lb}: statements list is required")
                else:
                    for j, st in enumerate(sts):
                        if isinstance(st, dict):
                            check_quote(st, f"{lb}.statement[{j}]", require_quote=True)
                    res = it.get("resolution")
                    if res not in ("resolved", "unresolved"):
                        _err(errs, f"consistency_review {lb}: resolution must be resolved|unresolved")
                    if res == "unresolved" and not str(it.get("note", "")).strip():
                        _err(errs, f"consistency_review {lb}: unresolved conflicts need a note")
                    for t in it.get("affects_targets", []) or []:
                        if t in targets:
                            inspected.add(t)
        # collect target coverage hints
        for it in items:
            if isinstance(it, dict):
                for t in (it.get("affects_targets") or []) + (it.get("applies_to") or []):
                    if t in targets:
                        inspected.add(t)
    missing = [t for t in targets if t not in inspected]
    if missing:
        _err(errs, "consistency_review does not record inspection for targets: " + ", ".join(missing)
                  + " (add them to inspection_scope.targets or affects_targets/applies_to)")
    # need at least two distinct non-target manuscript/source locators overall to be more than a stub
    locs = set()
    for key in ("terminology", "reference_anchors", "scientific_conditions", "source_conflicts"):
        for it in cr.get(key, []) or []:
            if not isinstance(it, dict):
                continue
            if it.get("locator"):
                locs.add(it["locator"])
            for u in it.get("uses", []) or []:
                if isinstance(u, dict) and u.get("locator"):
                    locs.add(u["locator"])
            for st in it.get("statements", []) or []:
                if isinstance(st, dict) and st.get("locator"):
                    locs.add(st["locator"])
    if len(locs) < 2:
        warns.append("consistency_review cites fewer than 2 distinct locators; inspect more related definitions/methods/results")
    scope = cr.get("inspection_scope")
    if not isinstance(scope, dict):
        warns.append("consistency_review.inspection_scope missing; add {targets:[...], related_locators:[...]}")
    return cr


def validate_work(work: Path, allow_partial=False):
    errs, warns = [], []
    ir, src, proposals, store, state, versions, decisions = T.load_work(work)
    state, versions = T.ensure_state(work, ir, store, src)
    accepted = state.get("accepted", [])
    rejected = state.get("rejected", [])
    targets = ir.get("targets", [])
    tmap = ir.get("target_map", {})

    # targets
    for t in targets:
        if not tmap.get(t):
            _err(errs, f"target {t} is unmapped in work/target_map.json")
    for cid in accepted:
        entry = store.get(cid)
        if not entry:
            _err(errs, f"accepted change {cid} missing from proposal_store")
            continue
        prop = entry["proposal"]
        verrs, _, _ = T.validate_proposal(prop, ir, src)
        for e in verrs:
            _err(errs, f"accepted change {cid} invalid: {e}")
        if entry.get("sha256") != M.sha256_text(json.dumps(prop, sort_keys=True, ensure_ascii=False)):
            _err(errs, f"accepted change {cid} snapshot hash mismatch (proposal_store was modified)")
    for t in targets:
        anns = [c for c in accepted if store.get(c, {}).get("proposal", {}).get("target_id") == t]
        if not anns:
            if allow_partial:
                warns.append(f"target {t} has no accepted annotation (partial deliverable)")
            else:
                _err(errs, f"target {t} has no accepted annotation")
        elif len(anns) > 1:
            _err(errs, f"target {t} has multiple accepted annotations: {anns}")
    for cid in rejected:
        if cid not in store:
            _err(errs, f"rejected change {cid} missing from proposal_store")

    # decisions: reasons & consistency with store decisions
    for cid in accepted + rejected:
        if cid in store and not store[cid].get("decided"):
            _err(errs, f"change {cid} appears in state but proposal_store is not marked decided")
    for d in decisions:
        if d.get("action") == "reject" and not str(d.get("reason", "")).strip():
            _err(errs, f"reject decision for {d.get('change_id')} has no reason")
        if d.get("action") == "accept" and d.get("change_id") not in store:
            _err(errs, f"accept decision for unknown change {d.get('change_id')}")

    # versions: render each and check recorded hashes
    seen_versions = set()
    for v in versions:
        vno = v["version"]
        if vno in seen_versions:
            _err(errs, f"duplicate version number {vno}")
        seen_versions.add(vno)
        if v.get("parent") is not None and v["parent"] not in seen_versions:
            _err(errs, f"version v{vno} parent v{v['parent']} is not an earlier version")
        for cid in v.get("accepted", []):
            if cid not in store:
                _err(errs, f"version v{vno} accepted id {cid} missing from proposal_store")
        r = T.render_for_work(ir, v.get("accepted", []), store, work)
        if r["content_sha256"] != v.get("content_sha256"):
            _err(errs, f"version v{vno} content hash mismatch (recorded {str(v.get('content_sha256'))[:12]} "
                       f"vs rendered {r['content_sha256'][:12]})")
        if v.get("op") in ("rollback", "reapply") and not v.get("verified_against_source"):
            _err(errs, f"version v{vno} {v.get('op')} was not verified against its source version")
    cur = next((v for v in versions if v["version"] == state.get("version")), None)
    if not cur:
        _err(errs, "state.json version is missing from versions.json")
    elif sorted(cur.get("accepted", [])) != sorted(accepted):
        _err(errs, "state.json accepted set does not match the current version")
    if not any(v.get("op") == "rollback" for v in versions):
        warns.append("no rollback version recorded (workorder asks for version comparison and rollback)")
    if not any(v.get("op") == "reapply" for v in versions):
        warns.append("no reapply version recorded (workorder asks for rollback/reapplication)")
    if not any(v.get("op") == "accept" for v in versions) and accepted:
        warns.append("no accept versions recorded")

    # consistency review
    cr = validate_consistency(work, ir, src, errs, warns)

    # fault injections
    fi = M.read_json(work / "fault_injections.json")
    if not fi:
        _err(errs, "work/fault_injections.json missing: run scripts/faults.py to record controlled "
                    "invalid operations with unchanged state")
    else:
        if fi.get("status") != "pass":
            _err(errs, "fault_injections.json status is not pass")
        if fi.get("faults_executed", 0) < 5:
            _err(errs, f"fault_injections.json has only {fi.get('faults_executed', 0)} executed faults (need >=5)")
        if not fi.get("all_states_unchanged"):
            _err(errs, "fault_injections.json reports a fault that changed state")
        if not fi.get("real_state_unchanged"):
            _err(errs, "fault_injections.json reports the real work state changed during fault injection")
        if not fi.get("all_errors_matched"):
            _err(errs, "fault_injections.json reports an expected error that did not match")

    stats = {
        "case_id": ir.get("case_id"), "targets": len(targets),
        "annotated_targets": sum(1 for t in targets if any(
            store.get(c, {}).get("proposal", {}).get("target_id") == t for c in accepted)),
        "accepted": len(accepted), "rejected": len(rejected),
        "versions": len(versions), "current_version": state.get("version"),
        "content_sha256": versions[-1]["content_sha256"] if versions else None,
        "decisions": len(decisions), "consistency_review": bool(cr),
        "faults_executed": (fi or {}).get("faults_executed", 0),
    }
    return errs, warns, stats


def validate_outputs(work: Path, outputs: Path):
    """Verify exported artifacts preserve the originals and expose every contract field."""
    errs, warns = [], []
    ir, src, proposals, store, state, versions, decisions = T.load_work(work)
    state, versions = T.ensure_state(work, ir, store, src)
    accepted = state.get("accepted", [])
    required = ["result.json", "revised_manuscript.md" if _any_text(ir) else "revised_manuscript.json",
                "evidence_map.json", "preserved_facts.json", "change_log.json",
                "version_history.json", "edit_receipts.json", "fault_injections.json",
                "preview.html", "diff_report.md", "uncertainties.json"]
    for f in required:
        if not (outputs / f).exists():
            _err(errs, f"required output missing: {f}")
    if not (outputs / "original").exists():
        _err(errs, "original/ directory missing (original manuscript copies)")
    if not (outputs / "revised").exists():
        _err(errs, "revised/ directory missing (editable revised chapters)")

    # preservation: original copies byte identical; stripped revised chapters equal original text
    for entry in ir["manuscript"]["files"]:
        path = entry["path"]
        orig_in = entry.get("original_input") or path
        orig_src = Path(ir.get("input_dir", "/input")) / orig_in
        if not orig_src.exists():
            orig_src = work / orig_in
        if not orig_src.exists():
            _err(errs, f"cannot locate original chapter {orig_in} to verify preservation")
            continue
        copied = outputs / "original" / orig_in
        if not copied.exists():
            _err(errs, f"original copy missing: original/{orig_in}")
        elif M.sha256_bytes(copied.read_bytes()) != M.sha256_bytes(orig_src.read_bytes()):
            _err(errs, f"original copy differs from input bytes: original/{orig_in}")
        rev = outputs / "revised" / path
        if not rev.exists():
            _err(errs, f"revised chapter missing: revised/{path}")
            continue
        rev_text = M.read_text(rev)
        if entry.get("kind") == "json":
            try:
                orig_obj = json.loads(M.read_text(orig_src))
                rev_obj = json.loads(rev_text)
            except Exception as e:
                _err(errs, f"revised JSON chapter is not valid JSON ({path}): {e}")
                continue
            added = ["$.editorial_metadata"]
            for b in ir["blocks"]:
                if b.get("file") == path and b.get("json_path"):
                    jp = "$"
                    for x in b["json_path"]:
                        jp += f"[{x}]" if isinstance(x, int) else f".{x}"
                    added.append(jp + ".editorial_annotations")
            problems = M.json_preserved(orig_obj, rev_obj, added_paths=added)
            for p in problems[:5]:
                _err(errs, f"original JSON values changed in {path}: {p}")
        else:
            if entry.get("converted"):
                if len(M.strip_annotations(rev_text)[1]) != len(accepted):
                    _err(errs, f"revised {path} annotation count does not match accepted changes")
                continue
            clean, anns = M.strip_annotations(rev_text)
            if clean != M.read_text(orig_src):
                _err(errs, f"revised {path} is not the original text plus marked annotations "
                           f"(unicode/byte preservation broken)")
            ids = [a["change_id"] for a in anns]
            if sorted(ids) != sorted(accepted):
                _err(errs, f"revised {path} annotation markers {ids} != accepted {accepted}")
            for a in anns:
                tgt = next((store[c]["proposal"]["target_id"] for c in accepted
                            if store[c]["proposal"]["change_id"] == a["change_id"]), None)
                if tgt and a["target_id"] != tgt:
                    _err(errs, f"annotation {a['change_id']} marker target {a['target_id']} != {tgt}")
    # JSON manuscripts: marker count via editorial metadata
    for entry in ir["manuscript"]["files"]:
        if entry.get("kind") == "json":
            rev = outputs / "revised" / entry["path"]
            if rev.exists():
                try:
                    obj = json.loads(M.read_text(rev))
                    meta = obj.get("editorial_metadata", {})
                    ids = [a["change_id"] for a in meta.get("annotations", [])]
                    if sorted(ids) != sorted(accepted):
                        _err(errs, f"revised JSON {entry['path']} annotations {ids} != accepted {accepted}")
                except Exception:
                    pass

    # evidence map / annotations
    em = M.read_json(outputs / "evidence_map.json", {}) or {}
    anns = em.get("annotations", []) if isinstance(em, dict) else []
    if sorted(a.get("change_id") for a in anns if isinstance(a, dict)) != sorted(accepted):
        _err(errs, "evidence_map.json annotations do not match accepted changes")
    for a in anns:
        if not a.get("source_evidence"):
            _err(errs, f"evidence_map annotation {a.get('change_id')} has no source_evidence")
        if not a.get("context_check"):
            _err(errs, f"evidence_map annotation {a.get('change_id')} has no context_check")

    # result.json
    res = M.read_json(outputs / "result.json")
    if not isinstance(res, dict):
        _err(errs, "result.json missing or invalid")
    else:
        if res.get("case_id") != ir.get("case_id"):
            _err(errs, f"result.json case_id {res.get('case_id')!r} != {ir.get('case_id')!r}")
        if res.get("status") not in ("ok", "partial", "failed"):
            _err(errs, f"result.json status invalid: {res.get('status')!r}")
        for key in (ir.get("output_contract") or {}):
            if key == "case_id":
                continue
            val = res.get(key)
            if val in (None, ""):
                _err(errs, f"result.json missing output_contract field {key!r}")
            elif isinstance(val, str) and not (outputs / val).exists():
                _err(errs, f"result.json field {key!r} points to missing file {val!r}")
        if res.get("status") != "ok":
            warns.append(f"result.json status is {res.get('status')} (not ok)")

    # change log / version history consistency
    cl = M.read_json(outputs / "change_log.json", {}) or {}
    if len(cl.get("decisions", [])) != len(decisions):
        _err(errs, "change_log.json decision count does not match decisions.jsonl")
    vh = M.read_json(outputs / "version_history.json", {}) or {}
    if len(vh.get("versions", [])) != len(versions):
        _err(errs, "version_history.json version count does not match versions.json")
    if vh.get("current_version") != state.get("version"):
        _err(errs, "version_history.json current_version does not match state.json")

    return errs, warns


def _any_text(ir):
    return any(f.get("kind") != "json" for f in ir["manuscript"]["files"])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--work", default="/app/work")
    ap.add_argument("--outputs", default=None)
    ap.add_argument("--strict", action="store_true")
    args = ap.parse_args()
    errs, warns, stats = validate_work(Path(args.work), allow_partial=not args.strict)
    if args.outputs:
        oerrs, owarns = validate_outputs(Path(args.work), Path(args.outputs))
        errs += oerrs
        warns += owarns
    print(json.dumps(stats, ensure_ascii=False, indent=2))
    for w in warns:
        print("WARN:", w)
    for e in errs:
        print("ERROR:", e)
    print("VALIDATE " + ("PASS" if not errs else f"FAIL ({len(errs)} errors)"))
    sys.exit(0 if not errs else 2)


if __name__ == "__main__":
    main()
