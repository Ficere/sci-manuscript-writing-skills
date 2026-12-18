#!/usr/bin/env python3
"""Revision tracking CLI: propose, accept, reject, status.

Every accept/reject is an append-only audit record in work/decisions.jsonl with the
state hash before and after.  Accepted changes create a new immutable version in
work/versions.json (content rendered deterministically from the immutable IR).

Usage:
  python3 track.py propose --work /app/work --changes /app/work/proposals.json
  python3 track.py accept  --work /app/work --change E01 [--reason "supports target claim"]
  python3 track.py accept  --work /app/work --change E02 --reconsider --reason "..."
  python3 track.py reject  --work /app/work --change E03 --reason "not grounded"
  python3 track.py status  --work /app/work
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import mslib as M
import tracklib as T


def now():
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def load_store(work):
    store = M.read_json(work / "proposal_store.json", {}) or {}
    return store


def save_store(work, store):
    M.write_json(work / "proposal_store.json", store)


def append_decision(work, rec):
    p = work / "decisions.jsonl"
    p.parent.mkdir(parents=True, exist_ok=True)
    with p.open("a", encoding="utf-8") as f:
        f.write(json.dumps(rec, ensure_ascii=False) + "\n")


def next_seq(decisions):
    return max([d.get("seq", 0) for d in decisions] + [0]) + 1


def receipt(work, name, obj):
    M.write_json(work / "receipts" / name, obj)


def cmd_propose(args):
    work = Path(args.work)
    ir, src, _, store, state, versions, decisions = T.load_work(work)
    raw = M.read_json(args.changes)
    if raw is None:
        M.die(f"changes file not found: {args.changes}")
    if isinstance(raw, dict):
        items = raw.get("proposals") or raw.get("changes") or []
    else:
        items = raw
    if not isinstance(items, list) or not items:
        M.die("changes file must contain a non-empty list of proposals")

    errors, warns, normalized = [], [], []
    seen = set()
    for idx, item in enumerate(items):
        prop = dict(item) if isinstance(item, dict) else item
        cid = prop.get("change_id") if isinstance(prop, dict) else f"#{idx}"
        if cid in seen:
            errors.append(f"[{cid}] duplicate change_id in the same batch")
            continue
        seen.add(cid)
        errs, ws, norm = T.validate_proposal(prop, ir, src)
        errors += [f"[{cid}] {e}" for e in errs]
        warns += [f"[{cid}] {w}" for w in ws]
        normalized.append(norm)

    # immutability: a decided change id cannot be redefined; undecided proposals may be revised
    decided = set((state or {}).get("accepted", [])) | set((state or {}).get("rejected", [])) | \
              {cid for cid in store if store[cid].get("decided")}
    for p in normalized:
        if not isinstance(p, dict):
            continue
        cid = p.get("change_id")
        old = store.get(cid)
        if old:
            old_prop = old.get("proposal", old)
            same = json.dumps(old_prop, sort_keys=True, ensure_ascii=False) == \
                   json.dumps(p, sort_keys=True, ensure_ascii=False)
            if not same and (cid in decided or old.get("decided")):
                errors.append(f"[{cid}] already decided and immutable; create a new change_id instead of editing it")
    if errors:
        M.write_json(work / "proposal_errors.json", {"errors": errors, "warnings": warns})
        print("PROPOSE FAILED:")
        for e in errors:
            print("  -", e)
        for w in warns:
            print("  ~", w)
        sys.exit(2)

    for p in normalized:
        store[p["change_id"]] = {"proposal": p, "sha256": M.sha256_text(json.dumps(p, sort_keys=True, ensure_ascii=False)),
                                 "decided": False}
    save_store(work, store)
    M.write_json(work / "proposals.json", normalized)
    # remove stale error file
    ep = work / "proposal_errors.json"
    if ep.exists():
        ep.unlink()
    for w in warns:
        print("  ~", w)
    receipt(work, f"propose_{len(decisions) + len(normalized)}.json", {
        "type": "propose", "ts": now(), "count": len(normalized),
        "change_ids": [p["change_id"] for p in normalized],
        "targets": {p["change_id"]: p.get("target_id") for p in normalized},
        "validation": "passed",
    })
    print(f"PROPOSE OK: {len(normalized)} proposals registered for targets "
          + ", ".join(f"{p['change_id']}->{p['target_id']}" for p in normalized))


def _accepted_snapshot(accepted_ids, store):
    return {cid: store[cid]["sha256"] for cid in accepted_ids if cid in store}


def cmd_accept(args):
    work = Path(args.work)
    ir, src, _, store, state, versions, decisions = T.load_work(work)
    state, versions = T.ensure_state(work, ir, store, src)
    cid = args.change
    if cid not in store:
        M.die(f"E_UNKNOWN_CHANGE: change {cid!r} was never proposed", 2)
    entry = store[cid]
    prop = entry["proposal"]
    if cid in state.get("accepted", []):
        M.die(f"E_ALREADY_ACCEPTED: change {cid} is already accepted", 2)
    if cid in state.get("rejected", []) and not args.reconsider:
        M.die(f"E_REJECTED_NEEDS_RECONSIDER: change {cid} was rejected; pass --reconsider with a reason", 2)
    errs, _, _ = T.validate_proposal(prop, ir, src)
    if errs:
        M.die("E_PROPOSAL_INVALID: " + "; ".join(errs), 2)
    target = prop.get("target_id")
    for other in state.get("accepted", []):
        op = store.get(other, {}).get("proposal", {})
        if other != cid and op.get("target_id") == target:
            M.die(f"E_TARGET_ALREADY_ANNOTATED: target {target} already has accepted annotation {other}; "
                  f"rollback or drop the other one first", 2)

    before = versions[-1]
    new_accepted = list(state.get("accepted", [])) + [cid]
    rendered = T.render_for_work(ir, new_accepted, store, work)
    if rendered["content_sha256"] == before["content_sha256"]:
        M.die("E_NO_CONTENT_CHANGE: accepting this change would not alter the manuscript", 2)
    version_no = len(versions) + 1
    v = {"version": version_no, "parent": before["version"], "op": "accept",
         "change_id": cid, "accepted": new_accepted, "content_sha256": rendered["content_sha256"],
         "created_at": now(), "reason": args.reason or "",
         "proposal_sha256": entry["sha256"]}
    versions.append(v)
    M.write_json(work / "versions.json", versions)
    entry["decided"] = True
    entry["decided_at"] = v["created_at"]
    save_store(work, store)
    rec = {"seq": next_seq(decisions), "ts": v["created_at"], "actor": args.actor,
           "action": "accept", "change_id": cid, "target_id": target,
           "reason": args.reason or "", "version_before": before["version"],
           "version_after": version_no, "content_sha256_before": before["content_sha256"],
           "content_sha256_after": rendered["content_sha256"],
           "accepted_snapshot": _accepted_snapshot(new_accepted, store)}
    append_decision(work, rec)
    state = {"version": version_no, "accepted": new_accepted,
             "rejected": list(state.get("rejected", [])), "updated_at": v["created_at"]}
    M.write_json(work / "state.json", state)
    receipt(work, f"accept_{cid}.json", {"type": "accept", **rec})
    print(f"ACCEPT OK: {cid} -> target {target}; version {version_no} "
          f"(parent {before['version']}); content_sha256={rendered['content_sha256'][:16]}")


def cmd_reject(args):
    work = Path(args.work)
    ir, src, _, store, state, versions, decisions = T.load_work(work)
    state, versions = T.ensure_state(work, ir, store, src)
    cid = args.change
    if cid not in store:
        M.die(f"E_UNKNOWN_CHANGE: change {cid!r} was never proposed", 2)
    if not args.reason or len(args.reason.strip()) < 6:
        M.die("E_REASON_REQUIRED: rejecting a change requires --reason (>=6 chars)", 2)
    if cid in state.get("accepted", []):
        M.die(f"E_ACCEPTED_CANNOT_REJECT: change {cid} is already accepted; use versioning.py rollback", 2)
    if cid in state.get("rejected", []):
        M.die(f"E_ALREADY_REJECTED: change {cid} is already rejected", 2)
    before = versions[-1]
    entry = store[cid]
    entry["decided"] = True
    entry["decided_at"] = now()
    save_store(work, store)
    new_rejected = list(state.get("rejected", [])) + [cid]
    rec = {"seq": next_seq(decisions), "ts": entry["decided_at"], "actor": args.actor,
           "action": "reject", "change_id": cid, "target_id": entry["proposal"].get("target_id"),
           "reason": args.reason.strip(), "version_before": before["version"],
           "version_after": before["version"],
           "content_sha256_before": before["content_sha256"],
           "content_sha256_after": before["content_sha256"],
           "accepted_snapshot": _accepted_snapshot(state.get("accepted", []), store)}
    append_decision(work, rec)
    state["rejected"] = new_rejected
    state["updated_at"] = entry["decided_at"]
    M.write_json(work / "state.json", state)
    receipt(work, f"reject_{cid}.json", {"type": "reject", **rec})
    print(f"REJECT OK: {cid} -> target {rec['target_id']}; state content unchanged "
          f"({before['content_sha256'][:16]})")


def cmd_status(args):
    work = Path(args.work)
    ir, src, _, store, state, versions, decisions = T.load_work(work)
    state, versions = T.ensure_state(work, ir, store, src)
    accepted = state.get("accepted", [])
    rejected = state.get("rejected", [])
    print(f"case={ir.get('case_id')} version={state.get('version')} "
          f"content_sha256={versions[-1]['content_sha256'][:16]}")
    for t in ir.get("targets", []):
        cid = next((c for c in accepted if store.get(c, {}).get("proposal", {}).get("target_id") == t), None)
        print(f"  target {t} -> block {ir.get('target_map', {}).get(t)} -> "
              + (f"accepted {cid}" if cid else "NOT ANNOTATED"))
    print("proposals:")
    for cid, entry in sorted(store.items()):
        st = "accepted" if cid in accepted else ("rejected" if cid in rejected else "proposed")
        print(f"  {cid}: {st} target={entry['proposal'].get('target_id')} "
              f"certainty={entry['proposal'].get('certainty')}")
    print(f"versions: {len(versions)}; decisions: {len(decisions)}")


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("propose"); p.add_argument("--work", default="/app/work"); p.add_argument("--changes", required=True)
    a = sub.add_parser("accept"); a.add_argument("--work", default="/app/work"); a.add_argument("--change", required=True)
    a.add_argument("--reason", default=""); a.add_argument("--actor", default="agent"); a.add_argument("--reconsider", action="store_true")
    r = sub.add_parser("reject"); r.add_argument("--work", default="/app/work"); r.add_argument("--change", required=True)
    r.add_argument("--reason", required=True); r.add_argument("--actor", default="agent")
    s = sub.add_parser("status"); s.add_argument("--work", default="/app/work")
    args = ap.parse_args()
    {"propose": cmd_propose, "accept": cmd_accept, "reject": cmd_reject, "status": cmd_status}[args.cmd](args)


if __name__ == "__main__":
    main()
