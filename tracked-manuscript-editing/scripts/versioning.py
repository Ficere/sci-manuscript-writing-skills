#!/usr/bin/env python3
"""Version management for the tracked manuscript: list, diff, rollback, reapply, verify.

  python3 versioning.py list    --work /app/work
  python3 versioning.py diff    --work /app/work --from 1 --to 3 [--out /app/work/version_diff_1_3.md]
  python3 versioning.py rollback --work /app/work --to 1 --reason "revert to imported base"
  python3 versioning.py reapply  --work /app/work --from 3 --reason "restore accepted annotations"
  python3 versioning.py verify  --work /app/work

Rollback and reapply never rewrite history: each creates a NEW version whose content
sha256 is checked against the target/source version (reapplication must reproduce the
source version byte-for-byte).  Every operation is appended to work/decisions.jsonl
and work/receipts/.
"""
from __future__ import annotations

import argparse
import difflib
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import mslib as M
import tracklib as T


def now():
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def load(work):
    ir, src, proposals, store, state, versions, decisions = T.load_work(work)
    state, versions = T.ensure_state(work, ir, store, src)
    return ir, src, proposals, store, state, versions, decisions


def append_decision(work, rec):
    with (work / "decisions.jsonl").open("a", encoding="utf-8") as f:
        f.write(__import__("json").dumps(rec, ensure_ascii=False) + "\n")


def next_seq(decisions):
    return max([d.get("seq", 0) for d in decisions] + [0]) + 1


def find_version(versions, no):
    for v in versions:
        if int(v["version"]) == int(no):
            return v
    return None


def label(v):
    cid = v.get("change_id") or ""
    return f"v{v['version']} ({v['op']}{':' + cid if cid else ''})"


def cmd_list(args):
    _, _, _, _, state, versions, _ = load(Path(args.work))
    print(f"current version: v{state['version']}")
    for v in versions:
        mark = "*" if v["version"] == state["version"] else " "
        print(f"{mark} v{v['version']:>3}  op={v['op']:<9} parent={str(v.get('parent')):<4} "
              f"accepted={len(v.get('accepted', []))} sha={v['content_sha256'][:12]} "
              f"{('change=' + v['change_id']) if v.get('change_id') else ''} "
              f"{('reason=' + v['reason']) if v.get('reason') else ''}")


def diff_texts(files_a, files_b):
    out = []
    for name in sorted(set(files_a) | set(files_b)):
        a = files_a.get(name, "").splitlines(keepends=True)
        b = files_b.get(name, "").splitlines(keepends=True)
        if a == b:
            continue
        out.extend(difflib.unified_diff(a, b, fromfile=f"a/{name}", tofile=f"b/{name}", n=2))
    return out


def cmd_diff(args):
    work = Path(args.work)
    ir, src, _, store, state, versions, _ = load(work)
    va, vb = find_version(versions, args.from_id), find_version(versions, args.to_id)
    if not va or not vb:
        M.die("E_VERSION_NOT_FOUND: one of the versions does not exist")
    ra = T.render_for_work(ir, va.get("accepted", []), store, work)
    rb = T.render_for_work(ir, vb.get("accepted", []), store, work)
    diff_lines = diff_texts(ra["files"], rb["files"])
    added = [c for c in vb.get("accepted", []) if c not in va.get("accepted", [])]
    removed = [c for c in va.get("accepted", []) if c not in vb.get("accepted", [])]
    lines = [f"# Version diff v{va['version']} -> v{vb['version']}", ""]
    lines.append(f"- from: {label(va)} sha={va['content_sha256']}")
    lines.append(f"- to:   {label(vb)} sha={vb['content_sha256']}")
    lines.append(f"- annotations added: {', '.join(added) if added else '(none)'}")
    lines.append(f"- annotations removed: {', '.join(removed) if removed else '(none)'}")
    lines.append(f"- content identical: {va['content_sha256'] == vb['content_sha256']}")
    lines.append("")
    lines.append("## Unified diff (working chapters)")
    lines.append("")
    if diff_lines:
        lines.append("```diff")
        lines.extend(x.rstrip("\n") for x in diff_lines)
        lines.append("```")
    else:
        lines.append("(no textual difference)")
    text = "\n".join(lines) + "\n"
    if args.out:
        M.write_text(args.out, text)
        print(f"DIFF OK: v{va['version']} -> v{vb['version']}; wrote {args.out} "
              f"(annotations +{len(added)} -{len(removed)}, content_identical={va['content_sha256'] == vb['content_sha256']})")
    else:
        print(text)


def cmd_rollback(args):
    work = Path(args.work)
    ir, src, _, store, state, versions, decisions = load(work)
    target = find_version(versions, args.to)
    if not target:
        M.die(f"E_VERSION_NOT_FOUND: version v{args.to} does not exist", 2)
    current = versions[-1]
    if current["version"] == target["version"]:
        M.die(f"E_NOTHING_TO_ROLLBACK: current version is already v{target['version']}", 2)
    rendered = T.render_for_work(ir, target.get("accepted", []), store, work)
    if rendered["content_sha256"] == current["content_sha256"]:
        M.die(f"E_NOTHING_TO_ROLLBACK: v{args.to} has identical content to current v{current['version']}", 2)
    if rendered["content_sha256"] != target["content_sha256"]:
        M.die("E_ROLLBACK_HASH_MISMATCH: re-rendered target version does not match its recorded sha", 2)
    vno = len(versions) + 1
    v = {"version": vno, "parent": current["version"], "op": "rollback",
         "rolled_back_to": target["version"], "accepted": list(target.get("accepted", [])),
         "content_sha256": rendered["content_sha256"], "created_at": now(),
         "reason": args.reason or "", "verified_against_source": True}
    versions.append(v)
    M.write_json(work / "versions.json", versions)
    rec = {"seq": next_seq(decisions), "ts": v["created_at"], "actor": args.actor, "action": "rollback",
           "change_id": None, "target_id": None, "reason": args.reason or "",
           "version_before": current["version"], "version_after": vno,
           "rolled_back_to": target["version"],
           "content_sha256_before": current["content_sha256"],
           "content_sha256_after": rendered["content_sha256"],
           "accepted_snapshot": {c: store.get(c, {}).get("sha256") for c in v["accepted"]}}
    append_decision(work, rec)
    state = {"version": vno, "accepted": list(v["accepted"]),
             "rejected": list(state.get("rejected", [])), "updated_at": v["created_at"]}
    M.write_json(work / "state.json", state)
    M.write_json(work / "receipts" / f"rollback_v{current['version']}_to_v{target['version']}_v{vno}.json",
                 {"type": "rollback", **rec, "verified_against_source": True})
    print(f"ROLLBACK OK: v{current['version']} -> v{vno} (content = v{target['version']}, "
          f"sha verified {rendered['content_sha256'][:16]}; accepted={v['accepted']})")


def cmd_reapply(args):
    work = Path(args.work)
    ir, src, _, store, state, versions, decisions = load(work)
    source = find_version(versions, args.from_id)
    if not source:
        M.die(f"E_VERSION_NOT_FOUND: version v{args.from_id} does not exist", 2)
    current = versions[-1]
    target_accepted = list(source.get("accepted", []))
    if sorted(target_accepted) == sorted(current.get("accepted", [])):
        M.die(f"E_NOTHING_TO_REAPPLY: current version already has the same accepted set as v{source['version']}", 2)
    rendered = T.render_for_work(ir, target_accepted, store, work)
    if rendered["content_sha256"] != source["content_sha256"]:
        M.die("E_REAPPLY_HASH_MISMATCH: reapplying changes does not reproduce the source version content", 2)
    vno = len(versions) + 1
    v = {"version": vno, "parent": current["version"], "op": "reapply",
         "reapplied_from": source["version"], "accepted": target_accepted,
         "content_sha256": rendered["content_sha256"], "created_at": now(),
         "reason": args.reason or "", "verified_against_source": True}
    versions.append(v)
    M.write_json(work / "versions.json", versions)
    rec = {"seq": next_seq(decisions), "ts": v["created_at"], "actor": args.actor, "action": "reapply",
           "change_id": None, "target_id": None, "reason": args.reason or "",
           "version_before": current["version"], "version_after": vno,
           "reapplied_from": source["version"],
           "content_sha256_before": current["content_sha256"],
           "content_sha256_after": rendered["content_sha256"],
           "verified_against_source": True,
           "accepted_snapshot": {c: store.get(c, {}).get("sha256") for c in target_accepted}}
    append_decision(work, rec)
    state = {"version": vno, "accepted": target_accepted,
             "rejected": list(state.get("rejected", [])), "updated_at": v["created_at"]}
    M.write_json(work / "state.json", state)
    M.write_json(work / "receipts" / f"reapply_v{source['version']}_into_v{current['version']}_v{vno}.json",
                 {"type": "reapply", **rec})
    print(f"REAPPLY OK: v{current['version']} -> v{vno} (reproduces v{source['version']} "
          f"sha {rendered['content_sha256'][:16]}; accepted={target_accepted})")


def cmd_verify(args):
    work = Path(args.work)
    ir, src, _, store, state, versions, _ = load(work)
    bad = 0
    for v in versions:
        r = T.render_for_work(ir, v.get("accepted", []), store, work)
        ok = r["content_sha256"] == v["content_sha256"]
        bad += 0 if ok else 1
        print(f"  v{v['version']}: recorded={v['content_sha256'][:12]} rendered={r['content_sha256'][:12]} "
              f"{'OK' if ok else 'MISMATCH'}")
    cur = next((v for v in versions if v["version"] == state["version"]), None)
    if not cur or sorted(cur.get("accepted", [])) != sorted(state.get("accepted", [])):
        print("  ERROR: state.json accepted set does not match current version")
        bad += 1
    print("VERIFY " + ("PASS" if bad == 0 else f"FAIL ({bad} problems)"))
    sys.exit(0 if bad == 0 else 2)


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    l = sub.add_parser("list"); l.add_argument("--work", default="/app/work")
    d = sub.add_parser("diff"); d.add_argument("--work", default="/app/work")
    d.add_argument("--from", dest="from_id", required=True, type=int)
    d.add_argument("--to", dest="to_id", required=True, type=int)
    d.add_argument("--out", default="")
    rb = sub.add_parser("rollback"); rb.add_argument("--work", default="/app/work")
    rb.add_argument("--to", required=True, type=int); rb.add_argument("--reason", default="")
    rb.add_argument("--actor", default="agent")
    ra = sub.add_parser("reapply"); ra.add_argument("--work", default="/app/work")
    ra.add_argument("--from", dest="from_id", required=True, type=int)
    ra.add_argument("--reason", default=""); ra.add_argument("--actor", default="agent")
    v = sub.add_parser("verify"); v.add_argument("--work", default="/app/work")
    args = ap.parse_args()
    {"list": cmd_list, "diff": cmd_diff, "rollback": cmd_rollback,
     "reapply": cmd_reapply, "verify": cmd_verify}[args.cmd](args)


if __name__ == "__main__":
    main()
