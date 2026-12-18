#!/usr/bin/env python3
"""apply_edits.py — deterministic, provenance-preserving manuscript revision.

The agent authors `edits.json` (see reference/edit_manifest.md):

  {"edits": [
    {"id": "E01", "comment_ids": ["C1"], "sub_requirement_ids": ["C1.1"],
     "op": "replace", "find": "<exact baseline substring>", "replace": "<new text>",
     "reason": "...", "evidence_ids": ["EV1"]},
    {"id": "E02", "op": "rewrite_paragraph", "target": "P003", "replace": "<new paragraph>"},
    {"id": "E03", "op": "insert_after_paragraph", "target": "P004",
     "replace": "<new paragraph>"},
    {"id": "E04", "op": "insert_after_section", "section": "methods",
     "heading": "Sensitivity analysis", "replace": "<new section body>"}
  ]}

Edits are resolved to raw spans of the baseline text, checked for uniqueness and
overlap, then applied from the end so unrelated text is preserved byte-for-byte.
Outputs: revised_manuscript.md, edit_results.json, change_map.json,
change_map.md, revised_index.json.

Usage:
  python3 apply_edits.py --baseline /app/work/baseline.md --edits /app/work/edits.json \
      --work /app/work --outdir /app/output
"""
from __future__ import annotations

import argparse
import difflib
import json
import os
import re
import sys
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import textlib as tl  # noqa: E402

OPS = {"replace", "replace_in_paragraph", "rewrite_paragraph", "replace_paragraph",
       "delete_paragraph", "insert_after_paragraph", "insert_before_paragraph",
       "insert_after_section", "append_section", "replace_section", "delete_text"}


def resolve_section(index, key):
    if not key:
        return None
    k = str(key).strip().lower()
    for sec in index.get("sections", []):
        if str(sec.get("section", "")).lower() == k:
            return sec
    for sec in index.get("sections", []):
        h = str(sec.get("heading") or "").lower()
        if h and (k == h or k in h or h in k):
            return sec
    for sec in index.get("sections", []):
        if str(sec.get("heading_block") or "").lower() == k:
            return sec
    return None


def next_section_start(index, sec):
    starts = sorted(s["start"] for s in index.get("sections", []) if s.get("start", 0) > sec["start"]
                    and s.get("heading_block"))
    return starts[0] if starts else index["text_length"]


def locate_span(index, text, start, end):
    """Give a human/machine locator for a raw baseline span."""
    start = max(0, min(start, len(text)))
    end = max(start, min(end, len(text)))
    para = None
    for pid, p in index.get("paragraphs", {}).items():
        if p["start"] <= start < p["end"] or (start == end and p["start"] <= start <= p["end"]):
            para = (pid, p)
            break
    if para is None:
        # nearest following paragraph
        for pid, p in sorted(index.get("paragraphs", {}).items(), key=lambda kv: kv[1]["start"]):
            if p["start"] >= start:
                para = (pid, p)
                break
    quote = tl.normalize_ws(text[start:end])[:240] if end > start else ""
    if para:
        pid, p = para
        return {"paragraph_id": pid, "section": p.get("section"), "line_start": p.get("line_start"),
                "line_end": p.get("line_end"), "span": [start, end], "quote": quote}
    return {"paragraph_id": None, "section": None, "line_start": None, "line_end": None,
            "span": [start, end], "quote": quote}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--baseline", default=None)
    ap.add_argument("--edits", required=True)
    ap.add_argument("--work", default="/app/work")
    ap.add_argument("--outdir", default="/app/output")
    args = ap.parse_args()
    work = Path(args.work)
    outdir = Path(args.outdir)
    outdir.mkdir(parents=True, exist_ok=True)
    baseline_path = Path(args.baseline) if args.baseline else work / "baseline.md"
    if not baseline_path.exists():
        print(f"ERROR: baseline not found: {baseline_path} (run index_manuscript.py first)")
        return 2
    text = baseline_path.read_text(encoding="utf-8")
    index = tl.parse_manuscript(text, source_name=baseline_path.name)
    try:
        manifest = json.loads(Path(args.edits).read_text(encoding="utf-8"))
    except Exception as exc:
        print(f"ERROR: cannot parse edits.json: {exc}")
        return 2
    edits = manifest.get("edits") if isinstance(manifest, dict) else manifest
    if not isinstance(edits, list):
        print("ERROR: edits.json must be an object with an 'edits' list")
        return 2

    resolved, failed = [], []
    seen_ids = set()
    for i, e in enumerate(edits):
        if not isinstance(e, dict):
            failed.append({"index": i, "id": None, "error": "E_EDIT_SCHEMA: edit is not an object"})
            continue
        eid = str(e.get("id") or f"E{i + 1:02d}")
        if eid in seen_ids:
            failed.append({"id": eid, "error": "E_EDIT_DUP_ID: duplicate edit id"})
            continue
        seen_ids.add(eid)
        op = str(e.get("op") or "replace").strip().lower()
        if op not in OPS:
            failed.append({"id": eid, "error": f"E_EDIT_OP: unknown op {op!r}"})
            continue
        new = e.get("replace")
        if new is None:
            new = e.get("new") if e.get("new") is not None else ""
        new = str(new)
        find = e.get("find")
        target = e.get("target")
        span = None
        err = None
        if op in ("replace", "delete_text"):
            if not find:
                err = "E_EDIT_FIND: 'find' is required"
            else:
                find = str(find)
                positions = [m.start() for m in re.finditer(re.escape(find), text)]
                if not positions:
                    err = "E_EDIT_NOT_FOUND: find text not present in baseline (copy the exact substring)"
                else:
                    occ = e.get("occurrence")
                    if occ is None:
                        if len(positions) > 1:
                            err = f"E_EDIT_AMBIGUOUS: find text occurs {len(positions)} times; add context or 'occurrence'"
                        else:
                            span = (positions[0], positions[0] + len(find))
                    else:
                        k = int(occ)
                        if k < 1 or k > len(positions):
                            err = f"E_EDIT_OCCURRENCE: occurrence {k} out of range (1..{len(positions)})"
                        else:
                            span = (positions[k - 1], positions[k - 1] + len(find))
                if op == "delete_text":
                    new = ""
        elif op == "replace_in_paragraph":
            p = index["paragraphs"].get(str(target))
            if not p:
                err = f"E_EDIT_TARGET: paragraph {target!r} not found"
            elif not find:
                err = "E_EDIT_FIND: 'find' is required"
            else:
                find = str(find)
                ptext = text[p["start"]:p["end"]]
                positions = [m.start() for m in re.finditer(re.escape(find), ptext)]
                if len(positions) != 1:
                    err = f"E_EDIT_{'NOT_FOUND' if not positions else 'AMBIGUOUS'}: within {target} ({len(positions)} hits)"
                else:
                    span = (p["start"] + positions[0], p["start"] + positions[0] + len(find))
        elif op in ("rewrite_paragraph", "replace_paragraph"):
            p = index["paragraphs"].get(str(target))
            if not p:
                err = f"E_EDIT_TARGET: paragraph {target!r} not found"
            elif not new.strip():
                err = "E_EDIT_NEW: rewrite_paragraph needs non-empty 'replace'"
            else:
                span = (p["start"], p["end"])
        elif op == "delete_paragraph":
            p = index["paragraphs"].get(str(target))
            if not p:
                err = f"E_EDIT_TARGET: paragraph {target!r} not found"
            else:
                end = p["end"]
                m = re.match(r"\n{1,}(\s*\n)*", text[end:end + 40])
                # consume following blank line(s) so the document does not gain extra gaps
                tail = re.match(r"(?:\s*\n)+", text[end:end + 80])
                if tail and tail.end() > 0 and end + tail.end() <= len(text):
                    # only consume if what follows is a heading/paragraph start or end of doc
                    end2 = end + tail.end()
                    span = (p["start"], end2)
                else:
                    span = (p["start"], p["end"])
                new = ""
        elif op in ("insert_after_paragraph", "insert_before_paragraph"):
            p = index["paragraphs"].get(str(target))
            if not p:
                err = f"E_EDIT_TARGET: paragraph {target!r} not found"
            elif not new.strip():
                err = "E_EDIT_NEW: insertion needs non-empty 'replace'"
            else:
                if op == "insert_after_paragraph":
                    span = (p["end"], p["end"])
                    new = "\n\n" + new.strip()
                else:
                    span = (p["start"], p["start"])
                    new = new.strip() + "\n\n"
        elif op in ("insert_after_section", "append_section"):
            if op == "append_section":
                pos = len(text.rstrip("\n"))
                span = (pos, pos)
                new = "\n\n" + new.strip() + "\n"
            else:
                sec = resolve_section(index, e.get("section") or target)
                if not sec:
                    err = f"E_EDIT_SECTION: section {e.get('section') or target!r} not found"
                else:
                    # if the matched heading is a parent section with subsections sharing the same
                    # canonical name, insert after the LAST of those entries (end of the section)
                    secs = index.get("sections", [])
                    try:
                        k = secs.index(sec)
                    except ValueError:
                        k = -1
                    if k >= 0 and sec.get("heading_block"):
                        while k + 1 < len(secs) and secs[k + 1].get("section") == sec.get("section") \
                                and secs[k + 1].get("heading_block"):
                            k += 1
                        sec = secs[k]
                    pos = next_section_start(index, sec)
                    pos = len(text[:pos].rstrip("\n"))
                    span = (pos, pos)
                    new = "\n\n" + new.strip() + "\n"
            if e.get("heading") and not err:
                new = new.replace("\n\n", f"\n\n## {str(e['heading']).strip()}\n\n", 1) if not new.lstrip().startswith(
                    ("#", "##")) else new
        elif op == "replace_section":
            sec = resolve_section(index, e.get("section") or target)
            if not sec:
                err = f"E_EDIT_SECTION: section {e.get('section') or target!r} not found"
            elif not new.strip():
                err = "E_EDIT_NEW: replace_section needs non-empty 'replace'"
            else:
                end = next_section_start(index, sec)
                hb = sec.get("heading_block")
                body_start = sec["start"]
                if hb:
                    for b in index.get("blocks", []):
                        if b.get("id") == hb:
                            body_start = b["end"]
                            break
                # skip blank lines after the heading
                m = re.match(r"\s*", text[body_start:body_start + 80])
                if m:
                    body_start += m.end()
                end = len(text[:end].rstrip("\n"))
                span = (body_start, end)
                new = new.strip()
        if err:
            failed.append({"id": eid, "op": op, "error": err})
            continue
        if span is None:
            failed.append({"id": eid, "op": op, "error": "E_EDIT_INTERNAL: no span resolved"})
            continue
        resolved.append({"edit": e, "id": eid, "op": op, "span": span, "new": new})

    # overlap check (spans resolved against the baseline text)
    resolved.sort(key=lambda r: (r["span"][0], r["span"][1]))
    clean = []
    for r in resolved:
        if clean and r["span"][0] < clean[-1]["span"][1]:
            failed.append({"id": r["id"], "op": r["op"],
                           "error": f"E_EDIT_OVERLAP: overlaps edit {clean[-1]['id']}"})
            continue
        if clean and r["span"][0] == clean[-1]["span"][0] and r["span"][1] == clean[-1]["span"][1]:
            failed.append({"id": r["id"], "op": r["op"],
                           "error": f"E_EDIT_OVERLAP: identical span as edit {clean[-1]['id']}"})
            continue
        clean.append(r)

    # apply from the end
    revised = text
    for r in sorted(clean, key=lambda r: (r["span"][0], r["span"][1]), reverse=True):
        s, e = r["span"]
        revised = revised[:s] + r["new"] + revised[e:]
    # tidy: collapse 3+ blank lines introduced by edits (never touches single/double spacing)
    revised = re.sub(r"\n{4,}", "\n\n\n", revised).rstrip("\n") + "\n"

    revised_path = outdir / "revised_manuscript.md"
    revised_path.write_text(revised, encoding="utf-8")
    (work / "revised_manuscript.md").write_text(revised, encoding="utf-8")
    rev_index = tl.parse_manuscript(revised, source_name="revised_manuscript.md")
    (work / "revised_index.json").write_text(json.dumps(rev_index, ensure_ascii=False, indent=2), encoding="utf-8")

    applied = []
    for r in clean:
        e = r["edit"]
        s, end = r["span"]
        base_loc = locate_span(index, text, s, end)
        new_clean = r["new"].strip()
        rev_loc = None
        if new_clean:
            # signature text: skip an inserted markdown heading line (headings are not paragraphs)
            body = new_clean
            _lines = body.splitlines()
            if _lines and _lines[0].strip().startswith("#"):
                body = "\n".join(_lines[1:]).strip()
            first_line = (body.splitlines()[0].strip() if body.splitlines() else "")
            sig_candidates = [tl.normalize_ws(body)[:140], first_line[:100], tl.normalize_ws(body)[:50]]
            for sig in sig_candidates:
                if not sig:
                    continue
                hits = tl.locate_in_index(rev_index, sig)
                if hits:
                    h = hits[0]
                    rev_loc = {"paragraph_id": h["paragraph_id"], "section": h["section"],
                               "line_start": h["line_start"], "line_end": h["line_end"],
                               "quote": h["quote"], "verified": True}
                    break
        if rev_loc is None:
            if not new_clean:
                # deletion: anchor to the next surviving baseline paragraph
                anchor = None
                after = [p for p in sorted(index["paragraphs"].values(), key=lambda p: p["start"])
                         if p["start"] >= end]
                for p in after:
                    hits = tl.locate_in_index(rev_index, p["text"][:120])
                    if hits:
                        anchor = {"paragraph_id": hits[0]["paragraph_id"], "section": hits[0]["section"],
                                  "line_start": hits[0]["line_start"], "line_end": hits[0]["line_end"],
                                  "quote": hits[0]["quote"]}
                        break
                rev_loc = {"status": "deleted", "verified": True, "anchor_after_delete": anchor}
            else:
                rev_loc = {"status": "unverified", "verified": False,
                           "note": "replacement text not found verbatim in revised manuscript"}
        applied.append({
            "id": r["id"], "op": r["op"], "applied": True,
            "comment_ids": e.get("comment_ids") or ([e["comment_id"]] if e.get("comment_id") else []),
            "sub_requirement_ids": e.get("sub_requirement_ids") or
                                   ([e["sub_requirement_id"]] if e.get("sub_requirement_id") else []),
            "reason": e.get("reason") or "", "evidence_ids": e.get("evidence_ids") or [],
            "facts_exception": e.get("facts_exception"),
            "baseline_location": base_loc,
            "revised_location": rev_loc,
            "before_preview": tl.normalize_ws(text[s:end])[:180],
            "after_preview": tl.normalize_ws(new_clean)[:180],
            "chars_added": len(r["new"]) - (end - s),
        })

    # paragraph-level diff (for a human-readable change map)
    base_p = text
    diff = []
    b_paras = [index["paragraphs"][pid] for pid in index.get("paragraph_ids", [])]
    r_paras = [rev_index["paragraphs"][pid] for pid in rev_index.get("paragraph_ids", [])]
    sm = difflib.SequenceMatcher(a=[p["text"] for p in b_paras], b=[p["text"] for p in r_paras], autojunk=False)
    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        if tag == "equal":
            continue
        diff.append({
            "op": tag,
            "baseline_paragraphs": [b_paras[k]["pid"] for k in range(i1, i2)],
            "revised_paragraphs": [r_paras[k]["pid"] for k in range(j1, j2)],
            "baseline_preview": [tl.normalize_ws(b_paras[k]["text"])[:120] for k in range(i1, i2)],
            "revised_preview": [tl.normalize_ws(r_paras[k]["text"])[:120] for k in range(j1, j2)],
        })

    change_map = {
        "baseline": {"file": str(baseline_path), "sha256": tl.sha256_text(text), "paragraphs": len(b_paras)},
        "revised": {"file": "revised_manuscript.md", "sha256": tl.sha256_text(revised), "paragraphs": len(r_paras)},
        "edits": applied,
        "failed_edits": failed,
        "paragraph_diff": diff,
        "stats": {
            "edits_total": len(edits), "edits_applied": len(applied), "edits_failed": len(failed),
            "revised_paragraphs": len(r_paras),
            "diff_blocks": len(diff),
            "anchors_verified": sum(1 for a in applied if (a["revised_location"] or {}).get("verified")),
            "anchors_unverified": [a["id"] for a in applied if not (a["revised_location"] or {}).get("verified")],
        },
    }
    (outdir / "change_map.json").write_text(json.dumps(change_map, ensure_ascii=False, indent=2), encoding="utf-8")
    (work / "change_map.json").write_text(json.dumps(change_map, ensure_ascii=False, indent=2), encoding="utf-8")
    results = {"baseline": change_map["baseline"], "revised": change_map["revised"],
               "applied": applied, "failed": failed, "stats": change_map["stats"]}
    (outdir / "edit_results.json").write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")
    (work / "edit_results.json").write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")

    # human-readable change map
    md = ["# Change map — baseline → revised manuscript", "",
          f"- Baseline: `{baseline_path.name}` (sha256 {change_map['baseline']['sha256'][:16]}, "
          f"{len(b_paras)} paragraphs)",
          f"- Revised:  `revised_manuscript.md` (sha256 {change_map['revised']['sha256'][:16]}, "
          f"{len(r_paras)} paragraphs)",
          f"- Edits: {len(applied)} applied / {len(failed)} failed · anchors verified: "
          f"{change_map['stats']['anchors_verified']}/{len(applied)}", "",
          "| id | op | comments | baseline location | revised location | before → after | reason |",
          "|---|---|---|---|---|---|---|"]
    for a in applied:
        bl = a["baseline_location"]
        rl = a["revised_location"] or {}
        bls = f"{bl.get('paragraph_id') or '-'} · {bl.get('section') or '-'} · L{bl.get('line_start')}–{bl.get('line_end')}"
        if rl.get("status") == "deleted":
            rls = f"deleted (anchor after: {rl.get('anchor_after_delete', {}).get('paragraph_id') if rl.get('anchor_after_delete') else '-'})"
        else:
            rls = f"{rl.get('paragraph_id') or '-'} · {rl.get('section') or '-'} · L{rl.get('line_start')}–{rl.get('line_end')}" + \
                  ("" if rl.get("verified") else " · UNVERIFIED")
        md.append(f"| {a['id']} | {a['op']} | {', '.join(a['comment_ids']) or '-'} | {bls} | {rls} | "
                  f"{a['before_preview'][:60].replace('|', '/')} → {a['after_preview'][:60].replace('|', '/')} | "
                  f"{a['reason'][:80].replace('|', '/')} |")
    if failed:
        md += ["", "## Failed edits (must be fixed)", ""] + [f"- {f.get('id')}: {f.get('error')}" for f in failed]
    md += ["", "## Paragraph-level diff blocks", ""]
    for d in diff[:60]:
        md.append(f"- {d['op']}: base {', '.join(d['baseline_paragraphs']) or '-'} → revised "
                  f"{', '.join(d['revised_paragraphs']) or '-'} · {d['revised_preview'][0][:100] if d['revised_preview'] else '(deleted)'}")
    (outdir / "change_map.md").write_text("\n".join(md) + "\n", encoding="utf-8")

    print(f"edits: {len(edits)} total, {len(applied)} applied, {len(failed)} failed")
    print(f"revised: {revised_path} ({len(revised)} chars, {len(r_paras)} paragraphs)")
    for f in failed:
        print(f"  FAILED {f.get('id')}: {f.get('error')}")
    for a in applied:
        rl = a["revised_location"] or {}
        print(f"  {a['id']}: {a['baseline_location'].get('paragraph_id') or '-'} (L{a['baseline_location'].get('line_start')}) "
              f"-> {rl.get('paragraph_id') or rl.get('status')} (L{rl.get('line_start')}) verified={rl.get('verified')}")
    return 0 if not failed else 1


if __name__ == "__main__":
    sys.exit(main())
