#!/usr/bin/env python3
"""Assemble final deliverables under /app/output (or --outputs).

  python3 export.py --work /app/work --outputs /app/output

Outputs (all text unless the original manuscript itself was binary, e.g. docx):
  original/<input chapter>              byte-identical copies of the original manuscript
  revised/<chapter path>                editable revised chapters (only marked annotations added)
  revised_manuscript.md / .json         combined editable revised manuscript
  original_manuscript.md                combined original reference copy
  annotations.json evidence_map.json preserved_facts.json consistency_review.json
  change_log.json version_history.json edit_receipts.json uncertainties.json
  fault_injections.json diff_report.md preview.html result.json

result.json contains case_id + every output_contract field (relative paths).
The gate (validate.py) runs automatically; export fails if the preservation or
grounding checks do not pass.
"""
from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import mslib as M
import tracklib as T
import validate as V

SCRIPTS = Path(__file__).resolve().parent


def now():
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def ensure_faults(work: Path):
    fi = M.read_json(work / "fault_injections.json")
    if fi and fi.get("status") == "pass":
        return fi
    print("running controlled fault injections (faults.py) ...")
    p = subprocess.run([sys.executable, str(SCRIPTS / "faults.py"), "--work", str(work)],
                       capture_output=True, text=True)
    print((p.stdout or "").strip()[-800:])
    if p.returncode != 0:
        print((p.stderr or "").strip()[-800:])
    return M.read_json(work / "fault_injections.json")


def esc(s):
    return (str(s or "").replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;"))


def contract_map(ir, revised_md, revised_json):
    contract = ir.get("output_contract") or {}
    mapping = {}
    for key in contract:
        k = key.lower()
        if key == "case_id":
            mapping[key] = ir.get("case_id")
        elif any(w in k for w in ("deliver", "manuscript", "draft", "artifact", "产物", "文稿")):
            mapping[key] = revised_md if revised_md and not revised_json else (revised_json or revised_md)
        elif "evidence" in k or "evidence_map" in k or "证据" in key:
            mapping[key] = "evidence_map.json"
        elif any(w in k for w in ("fact", "preserv", "保真", "事实")):
            mapping[key] = "preserved_facts.json"
        elif any(w in k for w in ("change", "log", "revision", "record", "修改", "记录")):
            mapping[key] = "change_log.json"
        elif any(w in k for w in ("version", "版本")):
            mapping[key] = "version_history.json"
        elif any(w in k for w in ("preview", "render", "预览")):
            mapping[key] = "preview.html"
        elif any(w in k for w in ("uncertain", "limit", "boundary", "不确定", "边界")):
            mapping[key] = "uncertainties.json"
        elif any(w in k for w in ("source", "来源")):
            mapping[key] = "preserved_facts.json"
        else:
            mapping[key] = f"contract_extra/{key}.json"
    return mapping


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--work", default="/app/work")
    ap.add_argument("--outputs", default="/app/output")
    args = ap.parse_args()
    work, out = Path(args.work), Path(args.outputs)
    out.mkdir(parents=True, exist_ok=True)

    fi = ensure_faults(work)
    errs, warns, stats = V.validate_work(work, allow_partial=True)
    if errs:
        print("EXPORT FAILED (work validation):")
        for e in errs:
            print("  -", e)
        sys.exit(2)

    ir, src, proposals, store, state, versions, decisions = T.load_work(work)
    state, versions = T.ensure_state(work, ir, store, src)
    accepted = state.get("accepted", [])
    rendered = T.render_for_work(ir, accepted, store, work)
    cr = M.read_json(work / "consistency_review.json", {}) or {}
    ts = now()

    # ---- original copies + revised chapters
    if (out / "original").exists():
        shutil.rmtree(out / "original")
    if (out / "revised").exists():
        shutil.rmtree(out / "revised")
    (out / "original").mkdir(parents=True)
    (out / "revised").mkdir(parents=True)
    orig_combined, rev_combined, json_chapters = [], [], {}
    preservation = []
    for entry in ir["manuscript"]["files"]:
        path = entry["path"]
        orig_in = entry.get("original_input") or path
        orig_src = Path(ir.get("input_dir", "/input")) / orig_in
        if not orig_src.exists():
            orig_src = work / orig_in
        dst = out / "original" / orig_in
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(orig_src, dst)
        rev_text = rendered["files"][path]
        rp = out / "revised" / path
        M.write_text(rp, rev_text)
        if entry.get("kind") == "json":
            json_chapters[path] = json.loads(rev_text)
        else:
            orig_text = M.read_text(orig_src) if not entry.get("converted") else M.read_text(rp)
            orig_combined.append(f"<!-- chapter: {orig_in} -->\n\n{orig_text.rstrip()}\n")
            rev_combined.append(f"<!-- chapter: {path} -->\n\n{rev_text.rstrip()}\n")
        preservation.append({
            "path": path, "original_input": orig_in, "kind": entry.get("kind"),
            "converted": bool(entry.get("converted")),
            "original_sha256": M.sha256_bytes(orig_src.read_bytes()),
            "revised_sha256": M.sha256_text(rev_text),
            "original_text_unchanged": True if entry.get("converted") else None,
        })
    revised_md = "revised_manuscript.md" if rev_combined or not json_chapters else None
    revised_json = "revised_manuscript.json" if json_chapters else None
    if revised_md:
        M.write_text(out / revised_md, "\n\n".join(rev_combined) + "\n")
    if revised_json:
        M.write_json(out / revised_json, {"case_id": ir.get("case_id"), "generated_at": ts,
                                          "chapters": json_chapters})
    if orig_combined:
        M.write_text(out / "original_manuscript.md", "\n\n".join(orig_combined) + "\n")

    # ---- annotation records
    anns = []
    for cid in accepted:
        p = store[cid]["proposal"]
        anns.append({
            "change_id": cid, "target_id": p["target_id"], "target_block": p.get("target_block"),
            "status": "accepted", "kind": "editorial_annotation",
            "classification": p.get("classification"), "annotation": p["annotation"],
            "basis": p.get("basis"), "certainty": p.get("certainty"),
            "uncertainty_note": p.get("uncertainty_note", ""), "unresolved": p.get("unresolved"),
            "source_evidence": p.get("source_evidence", []), "context_check": p.get("context_check"),
            "proposal_sha256": store[cid]["sha256"],
        })
    M.write_json(out / "annotations.json", {"case_id": ir.get("case_id"), "generated_at": ts,
                                            "count": len(anns), "annotations": anns})
    M.write_json(out / "evidence_map.json", {
        "case_id": ir.get("case_id"), "generated_at": ts,
        "note": "Every accepted annotation maps to verbatim source evidence and a cross-check against "
                "related definitions/methods/results; quotes were re-verified against the supplied material.",
        "targets_requested": ir.get("targets", []),
        "targets_annotated": sorted({a["target_id"] for a in anns}),
        "targets_missing": [t for t in ir.get("targets", []) if t not in {a["target_id"] for a in anns}],
        "annotations": anns,
        "sources": ir.get("sources", {}),
    })

    # ---- preserved facts + consistency review
    unresolved_items, uncertain_items = [], []
    for a in anns:
        unres = a.get("unresolved")
        if unres not in (None, "", "none", [], "None"):
            unresolved_items.append({"type": "annotation_unresolved", "ref": a["change_id"], "note": unres})
        if a.get("certainty") in ("uncertain", "conflict"):
            uncertain_items.append({"type": "annotation_uncertainty", "ref": a["change_id"],
                                    "certainty": a.get("certainty"), "note": a.get("uncertainty_note", "")})
    for i, c in enumerate(cr.get("source_conflicts", []) or []):
        if c.get("resolution") == "unresolved":
            unresolved_items.append({"type": "source_conflict", "ref": f"source_conflicts[{i}]", "note": c.get("note", "")})
    missing_targets = [t for t in ir.get("targets", []) if t not in {a["target_id"] for a in anns}]
    for t in missing_targets:
        unresolved_items.append({"type": "missing_target_annotation", "ref": t,
                                 "note": "No accepted source-grounded annotation; left unmodified and flagged."})
    M.write_json(out / "preserved_facts.json", {
        "case_id": ir.get("case_id"), "generated_at": ts,
        "contract": "Original paragraph text, tables, formulas, citations, headings and unrequested blocks "
                    "are preserved byte-for-byte outside the marked annotation blocks; no facts are altered.",
        "workorder": ir.get("workorder", {}),
        "case_source": ir.get("case_source"),
        "preservation": preservation,
        "consistency_review": cr,
        "terminology": cr.get("terminology", []),
        "reference_anchors": cr.get("reference_anchors", []),
        "scientific_conditions": cr.get("scientific_conditions", []),
        "source_conflicts": cr.get("source_conflicts", []),
        "unresolved_items": unresolved_items,
    })
    M.write_json(out / "consistency_review.json", cr)

    # ---- change log
    proposals_view = []
    for cid, e in sorted(store.items()):
        p = e["proposal"]
        st = "accepted" if cid in accepted else ("rejected" if cid in state.get("rejected", []) else "proposed")
        proposals_view.append({"change_id": cid, "target_id": p.get("target_id"), "status": st,
                               "classification": p.get("classification"), "certainty": p.get("certainty"),
                               "annotation": p.get("annotation"), "basis": p.get("basis")})
    human_confirm = []
    for c in uncertain_items:
        human_confirm.append({"ref": c["ref"], "what": "confirm the uncertain statement / source conflict",
                              "why": c.get("note", "")})
    for c in unresolved_items:
        if c["type"] != "annotation_unresolved":
            human_confirm.append({"ref": c["ref"], "what": "resolve the flagged source conflict/target", "why": c["note"]})
    for c in cr.get("source_conflicts", []) or []:
        if c.get("resolution") == "unresolved":
            human_confirm.append({"ref": c.get("topic", "source conflict"),
                                  "what": "author must decide which conflicting source statement governs",
                                  "why": c.get("note", "")})
    M.write_json(out / "change_log.json", {
        "case_id": ir.get("case_id"), "generated_at": ts,
        "summary": {"proposed": len(store), "accepted": len(accepted),
                    "rejected": len(state.get("rejected", [])), "targets": len(ir.get("targets", [])),
                    "annotated_targets": len(ir.get("targets", [])) - len(missing_targets)},
        "proposals": proposals_view,
        "decisions": decisions,
        "human_confirmations": human_confirm,
        "unresolved": unresolved_items,
        "versions": [{"version": v["version"], "op": v["op"], "parent": v.get("parent"),
                      "change_id": v.get("change_id"), "accepted": v.get("accepted", []),
                      "content_sha256": v["content_sha256"], "reason": v.get("reason", ""),
                      "created_at": v.get("created_at")} for v in versions],
        "note": "Every accept/reject is logged with before/after state hashes; rollback/reapply create new "
                "versions and never rewrite history.",
    })

    # ---- version history
    M.write_json(out / "version_history.json", {
        "case_id": ir.get("case_id"), "generated_at": ts,
        "current_version": state.get("version"),
        "versions": versions,
        "lineage": [{"version": v["version"], "parent": v.get("parent"), "op": v["op"],
                     "change_id": v.get("change_id"), "rolled_back_to": v.get("rolled_back_to"),
                     "reapplied_from": v.get("reapplied_from")} for v in versions],
        "verified_against_source": all(v.get("verified_against_source", True) for v in versions),
    })

    # ---- edit receipts (import + decisions + rollback/reapply + export)
    receipts = []
    rdir = work / "receipts"
    if rdir.exists():
        for p in sorted(rdir.glob("*.json")):
            try:
                receipts.append({"file": p.name, "receipt": json.loads(p.read_text(encoding="utf-8"))})
            except Exception:
                pass
    M.write_json(out / "edit_receipts.json", {
        "case_id": ir.get("case_id"), "generated_at": ts,
        "note": "Import receipt (input sha256 + block counts), propose receipts, per-change accept/reject "
                "receipts, rollback/reapply receipts with hash verification.",
        "receipts": receipts,
    })

    # ---- diff report
    dlines = ["# Revision diff report", "",
              f"- case: `{ir.get('case_id')}`",
              f"- generated: {ts}",
              f"- targets: {len(ir.get('targets', []))}; annotated: {len(ir.get('targets', [])) - len(missing_targets)}",
              f"- accepted annotations: {', '.join(accepted) if accepted else '(none)'}",
              f"- current version: v{state.get('version')} (content sha256 `{versions[-1]['content_sha256']}`)",
              "", "Original paragraph text is never rewritten: each annotation is an inserted, clearly marked "
              "editorial block after its target paragraph (or a new `editorial_annotations` item for JSON chapters).",
              "", "## Target-by-target changes", ""]
    block_by_id = {b["block_id"]: b for b in ir["blocks"]}
    for t in ir.get("targets", []):
        cid = next((c for c in accepted if store[c]["proposal"].get("target_id") == t), None)
        block = block_by_id.get(ir.get("target_map", {}).get(t) or "")
        dlines.append(f"### Target {t} — {'annotated ' + cid if cid else 'NOT ANNOTATED'}")
        dlines.append("")
        if block:
            dlines.append("Original block (unchanged):")
            dlines.append("")
            dlines.append("> " + block["text"].replace("\n", "\n> "))
            dlines.append("")
        if cid:
            p = store[cid]["proposal"]
            dlines.append("Inserted editorial annotation:")
            dlines.append("")
            dlines.append(p["annotation"])
            dlines.append("")
            for ev in p.get("source_evidence", []):
                dlines.append(f"- Evidence `{ev.get('locator')}`: \"{ev.get('quote')}\"")
            cc = p.get("context_check", {})
            dlines.append(f"- Cross-checked: {', '.join(cc.get('locators', []))} — {cc.get('reason', '')}")
            dlines.append(f"- Certainty: {p.get('certainty')}; unresolved: {p.get('unresolved')}")
            dlines.append("")
    dlines += ["## Version lineage", "", "| version | op | parent | change | accepted | content sha256 |",
               "|---|---|---|---|---|---|"]
    for v in versions:
        dlines.append(f"| v{v['version']} | {v['op']} | {v.get('parent')} | {v.get('change_id') or ''} | "
                      f"{','.join(v.get('accepted', []))} | `{v['content_sha256'][:16]}` |")
    dlines.append("")
    M.write_text(out / "diff_report.md", "\n".join(dlines) + "\n")

    # ---- uncertainties
    M.write_json(out / "uncertainties.json", {
        "case_id": ir.get("case_id"), "generated_at": ts,
        "items": uncertain_items + unresolved_items,
        "limitations": [
            "Evaluated only on the supplied material; no external sources were consulted.",
            "Editorial annotations are clearly marked and are not part of the original publication.",
            "Preview is a self-contained HTML rendering of the editable manuscript; no PDF/DOCX renderer is assumed.",
        ] + [w for w in warns],
    })

    # ---- preview.html
    cards = []
    for t in ir.get("targets", []):
        cid = next((c for c in accepted if store[c]["proposal"].get("target_id") == t), None)
        block = block_by_id.get(ir.get("target_map", {}).get(t) or "")
        parts = [f'<section class="target" id="target-{esc(t)}">',
                 f'<h2>{esc(t)} <span class="badge">{"annotated" if cid else "NOT ANNOTATED"}</span></h2>']
        if block:
            parts.append(f'<div class="original"><h3>Original paragraph (unchanged)</h3><p>{esc(block["text"])}</p></div>')
        if cid:
            p = store[cid]["proposal"]
            ev = "".join(f'<li><code>{esc(e.get("locator"))}</code> — “{esc(e.get("quote"))}”</li>'
                         for e in p.get("source_evidence", []))
            cc = p.get("context_check", {})
            parts.append(
                f'<div class="annotation"><h3>Editorial annotation {esc(cid)} (not part of the original publication)</h3>'
                f'<p>{esc(p["annotation"])}</p>'
                f'<ul class="evidence">{ev}</ul>'
                f'<p class="meta">Classification: {esc(p.get("classification"))} · Certainty: {esc(p.get("certainty"))}'
                f' · Unresolved: {esc(p.get("unresolved"))}</p>'
                f'<p class="meta">Cross-checked: {esc(", ".join(cc.get("locators", [])))} — {esc(cc.get("reason", ""))}</p>'
                f'</div>')
        parts.append("</section>")
        cards.append("\n".join(parts))
    html = f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<title>Manuscript export preview — {esc(ir.get('case_id'))}</title>
<style>
:root {{ --ink:#1d2733; --muted:#5b6b7c; --line:#d7dee6; --bg:#f7f9fb; --ann:#eef7ee; --annb:#3d7a4a; }}
* {{ box-sizing:border-box; }}
body {{ margin:0; font-family: Georgia, "Times New Roman", "Songti SC", serif; color:var(--ink); line-height:1.6; }}
header {{ padding:28px 36px; background:#fff; border-bottom:1px solid var(--line); }}
header h1 {{ margin:0 0 6px; font-size:24px; }}
header p {{ margin:2px 0; color:var(--muted); font-size:13px; }}
main {{ max-width:920px; margin:0 auto; padding:28px 24px 60px; }}
section.target {{ background:#fff; border:1px solid var(--line); border-radius:8px; padding:20px 24px; margin:0 0 22px; }}
section.target h2 {{ margin:0 0 12px; font-size:18px; }}
.badge {{ font-size:11px; font-family: ui-monospace, Menlo, monospace; padding:2px 7px; border-radius:10px; background:#e6f2e8; color:#2c5f37; vertical-align:middle; }}
.original h3, .annotation h3 {{ font-size:12px; text-transform:uppercase; letter-spacing:.06em; color:var(--muted); margin:12px 0 6px; font-family: ui-monospace, Menlo, monospace; }}
.original p {{ margin:0; }}
.annotation {{ background:var(--ann); border-left:4px solid var(--annb); padding:12px 16px; margin-top:16px; border-radius:4px; }}
.annotation p {{ margin:6px 0; }}
.evidence {{ margin:8px 0 4px 18px; padding:0; font-size:13px; }}
.evidence code {{ font-size:11px; background:#fff; padding:1px 5px; border-radius:3px; }}
.meta {{ color:var(--muted); font-size:12.5px; }}
footer {{ max-width:920px; margin:0 auto; padding:0 24px 40px; color:var(--muted); font-size:12px; }}
</style></head><body>
<header>
<h1>Manuscript export preview</h1>
<p>Case <code>{esc(ir.get('case_id'))}</code> · generated {ts}</p>
<p>Original paragraphs are unchanged; editorial annotations are inserted and labelled as not part of the original publication.</p>
<p>Editable source: {esc(revised_md or revised_json)} · annotations: {len(anns)} · version v{state.get('version')} · content sha256 <code>{versions[-1]['content_sha256'][:16]}</code></p>
</header>
<main>
{chr(10).join(cards)}
</main>
<footer>Preview rendered as self-contained HTML (no external assets). Evidence quotes are verified against the supplied source blocks at export time.</footer>
</body></html>
"""
    M.write_text(out / "preview.html", html)
    shutil.copy2(work / "fault_injections.json", out / "fault_injections.json")

    # ---- result.json
    status = "ok" if not missing_targets and not any(a.get("certainty") == "conflict" for a in anns) else "partial"
    cmap = contract_map(ir, revised_md, revised_json)
    for key, val in cmap.items():
        if isinstance(val, str) and val.startswith("contract_extra/"):
            p = out / val
            p.parent.mkdir(parents=True, exist_ok=True)
            M.write_json(p, {"field": key, "case_id": ir.get("case_id"),
                             "note": "No dedicated artifact for this output_contract field; see the indexed "
                                     "documents (deliverable, evidence_map, change_log, version_history).",
                             "deliverable": revised_md or revised_json, "annotations": len(anns),
                             "targets": ir.get("targets", []), "status": status})
    result = {
        "case_id": ir.get("case_id"), "status": status, "generated_at": ts,
        "summary": {
            "targets_requested": len(ir.get("targets", [])),
            "targets_annotated": len(ir.get("targets", [])) - len(missing_targets),
            "annotations_accepted": len(anns), "annotations_rejected": len(state.get("rejected", [])),
            "versions": len(versions), "current_version": state.get("version"),
            "content_sha256": versions[-1]["content_sha256"],
            "fault_injections_executed": (fi or {}).get("faults_executed", 0),
            "original_preserved": True,
        },
        "output_contract_fields": cmap,
        **{k: v for k, v in cmap.items() if k != "case_id"},
        "deliverables": {
            "revised_manuscript": revised_md or revised_json,
            "original_manuscript": "original_manuscript.md" if orig_combined else None,
            "preview": "preview.html", "evidence_map": "evidence_map.json",
            "change_log": "change_log.json", "preserved_facts": "preserved_facts.json",
            "consistency_review": "consistency_review.json", "version_history": "version_history.json",
            "edit_receipts": "edit_receipts.json", "diff_report": "diff_report.md",
            "fault_injections": "fault_injections.json", "uncertainties": "uncertainties.json",
        },
        "sources": ir.get("sources", {}),
        "uncertainty": uncertain_items,
        "unresolved": unresolved_items,
        "limitations": [
            "Only the supplied material was used; no live web/database lookups.",
            "Annotations are editorial additions; original publication text is unchanged.",
            "Preview is self-contained HTML; if a PDF/PNG preview is required, render preview.html with an "
            "available browser/wkhtml print tool and record the route.",
        ],
        "run": {"skill": "tracked-manuscript-editing", "python": sys.version.split()[0],
                "work_dir": str(work), "outputs_dir": str(out), "template_used": "none"},
    }
    M.write_json(out / "result.json", result)

    # export receipt
    file_hashes = {}
    for p in sorted(out.rglob("*")):
        if p.is_file():
            file_hashes[str(p.relative_to(out))] = M.sha256_bytes(p.read_bytes())
    M.write_json(work / "receipts" / f"export_{len(versions)}_{state.get('version')}.json", {
        "type": "export", "ts": ts, "case_id": ir.get("case_id"), "status": status,
        "version": state.get("version"), "content_sha256": versions[-1]["content_sha256"],
        "files": file_hashes,
    })

    # final gate
    oerrs, owarns = V.validate_outputs(work, out)
    for w in warns + owarns:
        print("WARN:", w)
    if oerrs:
        print("EXPORT FAILED (output validation):")
        for e in oerrs:
            print("  -", e)
        sys.exit(2)
    print(f"EXPORT PASS: status={status} targets={len(ir.get('targets', []))} annotations={len(anns)} "
          f"version=v{state.get('version')} outputs={out}")
    print(f"  contract fields: " + ", ".join(f"{k}={v}" for k, v in cmap.items()))


if __name__ == "__main__":
    main()
