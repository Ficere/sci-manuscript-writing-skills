#!/usr/bin/env python3
"""build_deliverables.py — validate the revision package and assemble:
response_letter.md, evidence_checklist.md, preserved_facts.json,
version_ledger.json, changes.md, result.json; gate prints FINALIZE PASS/FAIL.

Inputs (in --work): baseline.md, baseline_index.json, comments.json,
revised_manuscript.md, revised_index.json, change_map.json, edit_results.json,
responses.json, evidence.json (optional), edits.json (optional copy).

Usage:
  python3 build_deliverables.py --work /app/work --outdir /app/output --input /input \
      [--responses /app/work/responses.json] [--evidence /app/work/evidence.json] \
      [--previous-ledger /app/work/previous_ledger.json] [--assign key=value ...]
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import textlib as tl  # noqa: E402

SKILL_VERSION = "manuscript-revision-response/1.0.0"
DECISIONS = {"accepted", "partially_accepted", "rejected", "clarified", "not_applicable"}
DECISION_LABEL = {
    "accepted": "Accepted (已修改)",
    "partially_accepted": "Partially accepted (部分采纳)",
    "rejected": "Declined with rationale (不采纳，已说明理由)",
    "clarified": "Clarified without change (澄清说明)",
    "not_applicable": "Not applicable (不适用)",
}
TONE_LABEL = {
    "accept": "accepting (接受)",
    "clarify": "clarifying (澄清)",
    "polite_disagree": "polite disagreement (礼貌反驳)",
    "appeal": "appeal (申诉)",
}
EVIDENCE_STATUS = {"provided", "partial", "not_available", "planned"}
EVIDENCE_TYPES = {"experiment", "analysis", "data", "citation", "literature", "clarification", "text", "other"}


def jload(path, default=None):
    p = Path(path)
    if not p.exists():
        return default
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except Exception:
        return default


def find_case(case_json, work, inp):
    cands = [Path(case_json)] if case_json else []
    cands += [Path(inp) / "case.json", Path(inp) / "input" / "case.json"]
    for c in cands:
        if c.exists():
            try:
                obj = json.loads(c.read_text(encoding="utf-8"))
                if isinstance(obj, dict):
                    return obj, c
            except Exception:
                pass
    inv = jload(Path(work) / "case_inventory.json", {}) or {}
    if inv:
        return {"case_id": inv.get("case_id"), "output_contract": inv.get("output_contract") or {}}, Path(work) / "case_inventory.json"
    return {}, None


def map_contract_key(key, deliverables, case_id):
    k = (key or "").strip().lower()
    if k == "case_id":
        return case_id
    if any(x in k for x in ("preserv", "fact")):
        return deliverables.get("preserved_facts")
    if any(x in k for x in ("evidence", "source_map", "citation_map", "trace", "reference")):
        return deliverables.get("evidence")
    if any(x in k for x in ("response", "rebuttal", "letter", "reply", "point")):
        return deliverables.get("response_letter")
    if any(x in k for x in ("manuscript", "deliverable", "revised", "draft", "output", "article")):
        return deliverables.get("revised_manuscript")
    if any(x in k for x in ("change", "revision", "log", "diff")):
        return deliverables.get("change_map_md")
    if any(x in k for x in ("location", "anchor", "map")):
        return deliverables.get("change_map_json")
    if any(x in k for x in ("ledger", "version", "round")):
        return deliverables.get("version_ledger")
    if "comment" in k:
        return deliverables.get("comments")
    return deliverables.get("response_letter")


def pick_lang(comments, responses):
    text = " ".join([r.get("response_text", "") for r in responses] +
                    [c.get("quote", "") for c in comments.get("items", [])])
    zh = len([c for c in text if "\u4e00" <= c <= "\u9fff"])
    return "zh" if zh > max(20, len(text) * 0.15) else "en"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--work", default="/app/work")
    ap.add_argument("--outdir", default="/app/output")
    ap.add_argument("--input", default="/input")
    ap.add_argument("--case-json", default=None)
    ap.add_argument("--responses", default=None)
    ap.add_argument("--evidence", default=None)
    ap.add_argument("--previous-ledger", default=None)
    ap.add_argument("--assign", action="append", default=[])
    args = ap.parse_args()
    work = Path(args.work)
    outdir = Path(args.outdir)
    outdir.mkdir(parents=True, exist_ok=True)

    errors, warnings = [], []

    def err(code, msg):
        errors.append(f"{code}: {msg}")

    def warn(code, msg):
        warnings.append(f"{code}: {msg}")

    baseline_path = work / "baseline.md"
    revised_path = work / "revised_manuscript.md"
    if not baseline_path.exists() or not revised_path.exists():
        print("ERROR: baseline.md / revised_manuscript.md missing in", work)
        print("FINALIZE FAIL (missing inputs)")
        return 2
    baseline = baseline_path.read_text(encoding="utf-8")
    revised = revised_path.read_text(encoding="utf-8")
    base_index = jload(work / "baseline_index.json", None) or tl.parse_manuscript(baseline, "baseline.md")
    rev_index = jload(work / "revised_index.json", None) or tl.parse_manuscript(revised, "revised_manuscript.md")
    comments = jload(work / "comments.json", None)
    if not comments:
        err("E_INPUT_COMMENTS", "comments.json missing (run parse_comments.py)")
        comments = {"items": [], "flattened": [], "counts": {}}
    change_map = jload(work / "change_map.json", None) or {}
    edit_results = jload(work / "edit_results.json", None)
    if not edit_results:
        edit_results = {"applied": change_map.get("edits") or [], "failed": change_map.get("failed_edits") or [],
                        "stats": change_map.get("stats") or {}}
    responses_doc = jload(args.responses or work / "responses.json", None)
    if responses_doc is None:
        err("E_INPUT_RESPONSES", "responses.json missing (author the per-comment responses)")
        responses_doc = {"responses": []}
    responses = responses_doc.get("responses") if isinstance(responses_doc, dict) else responses_doc
    if not isinstance(responses, list):
        err("E_RESPONSE_SCHEMA", "responses.json must be {'responses': [...]}")
        responses = []
    evidence_doc = jload(args.evidence or work / "evidence.json", {"items": []}) or {"items": []}
    evidence_items = evidence_doc.get("items") if isinstance(evidence_doc, dict) else evidence_doc
    if not isinstance(evidence_items, list):
        err("E_EVIDENCE_SCHEMA", "evidence.json must be {'items': [...]}")
        evidence_items = []
    evidence_by_id = {}
    for i, ev in enumerate(evidence_items):
        if not isinstance(ev, dict):
            warn("W_EVIDENCE_SCHEMA", f"evidence item {i} is not an object")
            continue
        eid = ev.get("id")
        if not eid:
            err("E_EVIDENCE_ID", f"evidence item {i} has no id")
            continue
        if eid in evidence_by_id:
            err("E_EVIDENCE_DUP", f"duplicate evidence id {eid}")
        evidence_by_id[eid] = ev
        if ev.get("status") not in EVIDENCE_STATUS:
            err("E_EVIDENCE_STATUS", f"{eid}: status must be one of {sorted(EVIDENCE_STATUS)}, got {ev.get('status')!r}")
        if ev.get("status") in ("not_available", "partial") and not str(ev.get("cannot_do_reason") or "").strip():
            err("E_EVIDENCE_REASON", f"{eid}: status={ev.get('status')} needs cannot_do_reason explaining why/partly why")
        if ev.get("type") and ev.get("type") not in EVIDENCE_TYPES:
            warn("W_EVIDENCE_TYPE", f"{eid}: unknown evidence type {ev.get('type')!r}")

    # ---- indexes ---------------------------------------------------------
    subreq_by_id = {}
    subreqs_by_comment = {}
    for s in comments.get("flattened", []):
        subreq_by_id[s["id"]] = s
        subreqs_by_comment.setdefault(s["comment_id"], []).append(s)
    item_by_id = {it["id"]: it for it in comments.get("items", [])}
    edit_by_id = {}
    failed_edits = edit_results.get("failed") or change_map.get("failed_edits") or []
    for a in edit_results.get("applied") or change_map.get("edits") or []:
        edit_by_id[a["id"]] = a
    for f in failed_edits:
        err("E_EDIT_FAILED", f"edit {f.get('id')}: {f.get('error')}")
    unverified = (change_map.get("stats") or {}).get("anchors_unverified") or []
    for eid in unverified:
        err("E_EDIT_ANCHOR_UNVERIFIED", f"edit {eid}: replacement text not located in revised manuscript")

    # ---- responses validation -------------------------------------------
    covered = {}  # subreq id -> [response index]
    norm = lambda s: tl.normalize_ws(s)
    revised_norm = norm(revised)
    for ri, r in enumerate(responses):
        if not isinstance(r, dict):
            err("E_RESPONSE_SCHEMA", f"response[{ri}] is not an object")
            continue
        cid = r.get("comment_id") or r.get("comment")
        if cid not in item_by_id:
            err("E_RESPONSE_COMMENT", f"response[{ri}]: comment_id {cid!r} not in parsed comments")
            continue
        decision = str(r.get("decision") or "").strip().lower().replace("-", "_").replace(" ", "_")
        if decision not in DECISIONS:
            err("E_RESPONSE_DECISION", f"response[{ri}] ({cid}): decision must be one of {sorted(DECISIONS)}, got {r.get('decision')!r}")
        tone = str(r.get("tone") or "").strip().lower().replace("-", "_").replace(" ", "_")
        if tone not in TONE_LABEL:
            err("E_RESPONSE_TONE", f"response[{ri}] ({cid}): tone must be one of {sorted(TONE_LABEL)}, got {r.get('tone')!r}")
        text = str(r.get("response_text") or r.get("text") or "").strip()
        if len(text) < 25:
            err("E_RESPONSE_TEXT", f"response[{ri}] ({cid}): response_text too short (<25 chars) or missing")
        # sub-requirement coverage
        ids = r.get("sub_requirement_ids") or ([r["sub_requirement_id"]] if r.get("sub_requirement_id") else None)
        if r.get("covers_all"):
            ids = [s["id"] for s in subreqs_by_comment.get(cid, [])]
        if not ids:
            if len(subreqs_by_comment.get(cid, [])) > 1:
                err("E_RESPONSE_SUBREQ", f"response[{ri}] ({cid}): comment has {len(subreqs_by_comment[cid])} sub-requirements; set sub_requirement_ids or covers_all")
                ids = []
            else:
                ids = [s["id"] for s in subreqs_by_comment.get(cid, [])]
        if not ids and not subreqs_by_comment.get(cid):
            ids = [cid]
        for sid in ids:
            if sid in subreq_by_id and subreq_by_id[sid]["comment_id"] == cid:
                covered.setdefault(sid, []).append(ri)
            elif sid == cid and not subreqs_by_comment.get(cid):
                pass
            else:
                err("E_RESPONSE_SUBREQ", f"response[{ri}] ({cid}): sub-requirement {sid!r} does not belong to {cid}")
        r["_decision"] = decision
        r["_tone"] = tone
        r["_text"] = text
        r["_subreqs"] = ids
        r["_index"] = ri
        # edits
        eids = r.get("edit_ids") or ([r["edit_id"]] if r.get("edit_id") else [])
        for eid in eids:
            if eid not in edit_by_id:
                err("E_RESPONSE_EDIT_UNKNOWN", f"response[{ri}] ({cid}): edit {eid!r} was not applied (see edit_results.json)")
        if decision in ("accepted", "partially_accepted") and not eids:
            err("E_RESPONSE_NO_EDIT", f"response[{ri}] ({cid}): decision={decision} requires at least one applied edit_id (the change must really exist in revised_manuscript.md)")
        if decision in ("rejected", "clarified", "not_applicable") and len(text) < 45:
            err("E_RESPONSE_RATIONALE", f"response[{ri}] ({cid}): decision={decision} needs a substantive rationale (>=45 chars)")
        if decision == "partially_accepted" and not (r.get("limitations") or r.get("evidence_ids")):
            warn("W_PARTIAL_NO_LIMIT", f"response[{ri}] ({cid}): partially_accepted should state what was not done (limitations/evidence)")
        # evidence
        for evid in r.get("evidence_ids") or []:
            if evid not in evidence_by_id:
                err("E_EVIDENCE_UNKNOWN", f"response[{ri}] ({cid}): evidence {evid!r} not in evidence.json")
        # optional explicit anchor
        anchor = r.get("anchor") or r.get("manuscript_anchor")
        if anchor:
            if norm(anchor) not in revised_norm:
                err("E_RESPONSE_ANCHOR", f"response[{ri}] ({cid}): anchor not found verbatim in revised manuscript: {str(anchor)[:80]!r}")
            else:
                hits = tl.locate_in_index(rev_index, anchor)
                if hits:
                    r["_anchor_loc"] = hits[0]

    # coverage: every sub-requirement needs a response
    for cid, subs in subreqs_by_comment.items():
        for s in subs:
            if s["id"] not in covered:
                err("E_COVERAGE", f"sub-requirement {s['id']} ({cid}) has no response: {s['text'][:100]}")

    # evidence rules for evidence_needed sub-requirements
    for s in comments.get("flattened", []):
        if not s.get("evidence_needed"):
            continue
        refs = [ev for ev in evidence_items if s["id"] in (ev.get("sub_requirement_ids") or [])]
        if not refs:
            refs = [ev for ev in evidence_items if s["comment_id"] == s["comment_id"] and not ev.get("sub_requirement_ids")]
        if refs:
            continue
        # acceptable alternative: response explicitly declines/clarifies with rationale
        ris = covered.get(s["id"], [])
        ok = False
        for ri in ris:
            r = responses[ri]
            if r.get("_decision") in ("rejected", "clarified", "not_applicable") and len(str(r.get("limitations") or r.get("_text") or "")) >= 45:
                ok = True
            if r.get("limitations") and len(str(r["limitations"])) >= 30:
                ok = True
        if not ok:
            err("E_EVIDENCE_MISSING", f"sub-requirement {s['id']} needs evidence ({s.get('evidence_type')}): add an evidence item or explain in the response's limitations why it cannot be provided")

    # ---- preserved facts -------------------------------------------------
    base_facts = tl.extract_facts(baseline)
    rev_facts = tl.extract_facts(revised)
    base_keys = tl.fact_keys(base_facts)
    rev_keys = {k["key"] for k in tl.fact_keys(rev_facts)}
    rev_norm = revised_norm
    preserved, changed, unexplained = [], [], []
    for k in base_keys:
        val = k["value"]
        unit = (k.get("unit") or "").strip()
        token_re = re.escape(val) + (r"\s*" + re.escape(unit) if unit else "")
        # occurrence accounting: every baseline occurrence must still be present in the revised text
        base_count = len(re.findall(token_re, tl.normalize_ws(baseline)))
        rev_count = len(re.findall(token_re, rev_norm))
        if rev_count >= base_count and rev_count > 0:
            preserved.append({"key": k["key"], "value": val, "unit": unit,
                              "baseline_occurrences": base_count, "revised_occurrences": rev_count})
            continue
        # not present: was it touched by an applied edit?
        touching = []
        for eid, a in edit_by_id.items():
            before = str(a.get("before_preview") or "") + " " + str((a.get("baseline_location") or {}).get("quote") or "")
            after = str(a.get("after_preview") or "")
            if val in before and val not in after:
                touching.append(a)
        if touching:
            documented = any(a.get("facts_exception") for a in touching)
            entry = {"key": k["key"], "value": val, "unit": unit, "edit_ids": [a["id"] for a in touching],
                     "baseline_occurrences": base_count, "revised_occurrences": rev_count,
                     "facts_exception": next((a.get("facts_exception") for a in touching if a.get("facts_exception")), None),
                     "reason": next((a.get("reason") for a in touching if a.get("reason")), ""),
                     "context": k.get("example_context", "")[:160]}
            if documented:
                entry["status"] = "changed_and_documented"
                changed.append(entry)
            else:
                entry["status"] = "changed_without_facts_exception"
                warn("W_FACT_CHANGED", f"numeric fact {k['key']} changed by edit {', '.join(entry['edit_ids'])} "
                                        f"without facts_exception; add one if the correction is intentional")
                changed.append(entry)
        else:
            entry = {"key": k["key"], "value": val, "unit": unit,
                     "baseline_occurrences": base_count, "revised_occurrences": rev_count,
                     "context": k.get("example_context", "")[:160],
                     "status": "not_found_in_revised" if rev_count == 0 else "partially_missing"}
            unexplained.append(entry)
            warn("W_FACT_UNEXPLAINED", f"numeric fact {k['key']} (from baseline) is absent from the revised manuscript and no edit explains it")
    base_cites = {c["raw"] for c in base_facts["citations"]}
    rev_cites = {c["raw"] for c in rev_facts["citations"]}
    missing_cites = sorted(base_cites - rev_cites)
    if missing_cites:
        warn("W_CITATION_CHANGED", f"{len(missing_cites)} baseline citation marker(s) not present verbatim in revised: {missing_cites[:8]}")
    preserved_facts = {
        "baseline": {"numbers": len(base_facts["numbers"]), "unique_number_unit_keys": len(base_keys),
                     "citations": len(base_facts["citations"]), "stats_tokens": sorted(set(base_facts["stats_tokens"]))},
        "revised": {"numbers": len(rev_facts["numbers"]), "citations": len(rev_facts["citations"])},
        "preserved": preserved, "changed": changed, "unexplained_missing": unexplained,
        "citations": {"baseline_markers": sorted(base_cites), "revised_markers": sorted(rev_cites),
                      "missing_verbatim": missing_cites},
        "rule": "numbers/units/citations/terms must not change unless an applied edit documents the change with facts_exception",
        "summary": {"preserved": len(preserved), "changed_documented": sum(1 for c in changed if c["status"] == "changed_and_documented"),
                    "changed_undocumented": sum(1 for c in changed if c["status"] != "changed_and_documented"),
                    "unexplained_missing": len(unexplained)},
    }

    # ---- copies of machine-readable inputs --------------------------------
    def copy_json(src, name):
        p = Path(src)
        if p.exists():
            try:
                obj = json.loads(p.read_text(encoding="utf-8"))
                (outdir / name).write_text(json.dumps(obj, ensure_ascii=False, indent=2), encoding="utf-8")
            except Exception:
                shutil.copyfile(p, outdir / name)

    copy_json(work / "comments.json", "comments_parsed.json")
    if (work / "edits.json").exists():
        copy_json(work / "edits.json", "edit_manifest.json")
    (outdir / "responses.json").write_text(json.dumps(responses_doc, ensure_ascii=False, indent=2), encoding="utf-8")
    (outdir / "evidence.json").write_text(json.dumps(evidence_doc, ensure_ascii=False, indent=2), encoding="utf-8")
    (outdir / "change_map.json").write_text(json.dumps(change_map, ensure_ascii=False, indent=2), encoding="utf-8")
    (outdir / "edit_results.json").write_text(json.dumps(edit_results, ensure_ascii=False, indent=2), encoding="utf-8")
    shutil.copyfile(revised_path, outdir / "revised_manuscript.md")
    copy_json(work / "baseline_index.json", "baseline_index.json")
    copy_json(work / "revised_index.json", "revised_index.json")

    # ---- response letter --------------------------------------------------
    lang = pick_lang(comments, responses)
    title = revised.splitlines()[0].lstrip("#").strip() if revised.strip() else "Manuscript"
    L = ["# Response to reviewers (draft)", "",
         f"**Manuscript:** {title}",
         f"**Baseline:** `baseline.md` (sha256 {tl.sha256_text(baseline)[:16]}) → **Revised:** `revised_manuscript.md` "
         f"(sha256 {tl.sha256_text(revised)[:16]})",
         f"**Coverage:** {comments.get('counts', {}).get('items', len(comments.get('items', [])))} comments · "
         f"{comments.get('counts', {}).get('sub_requirements', len(comments.get('flattened', [])))} sub-requirements · "
         f"{len(responses)} responses · {len(edit_by_id)} applied edits · {len(evidence_by_id)} evidence items",
         "", "> Scope note: this is a controlled revision exercise on the designated baseline and the supplied "
         "comment summary. The comment text below is quoted from the supplied summary, not a claim about verbatim "
         "journal correspondence; no new experiments, journal acceptance or author actions are claimed beyond what "
         "`evidence.json` records. Any item marked not available is listed with its reason.", ""]
    # summary table
    resp_by_sub = {}
    for ri, r in enumerate(responses):
        if not isinstance(r, dict) or "_decision" not in r:
            continue
        for sid in r.get("_subreqs") or []:
            resp_by_sub.setdefault(sid, []).append(ri)
    L += ["## Summary matrix", "",
          "| Comment | Sub-req | Decision | Tone | Edits | Evidence | Response (first 60 chars) |",
          "|---|---|---|---|---|---|---|"]
    for s in comments.get("flattened", []):
        ris = resp_by_sub.get(s["id"], [])
        if not ris:
            L.append(f"| {s['comment_id']} | {s['id']} | — | — | — | — | **UNCOVERED** |")
            continue
        for ri in ris:
            r = responses[ri]
            L.append(f"| {s['comment_id']} | {s['id']} | {DECISION_LABEL.get(r['_decision'], r['_decision'])} | "
                     f"{TONE_LABEL.get(r['_tone'], r['_tone'])} | {', '.join(r.get('edit_ids') or []) or '—'} | "
                     f"{', '.join(r.get('evidence_ids') or []) or '—'} | "
                     f"{str(r.get('_text', ''))[:60].replace('|', '/')} |")
    L += ["", "## Point-by-point responses", ""]
    for it in comments.get("items", []):
        L.append(f"### {it['id']} — {it.get('reviewer', 'Reviewer')} · {it.get('type')} · {it.get('severity')}")
        L.append("")
        L.append("> " + str(it.get("quote", "")).replace("\n", " "))
        L.append("")
        subs = it.get("sub_requirements", [])
        if len(subs) > 1:
            L.append("**Sub-requirements parsed:**")
            for s in subs:
                L.append(f"- `{s['id']}` ({s['kind']}" + (f", evidence={s['evidence_type']}" if s.get("evidence_type") else "") + f"): {s['text']}")
            L.append("")
        ris = []
        for s in subs:
            ris.extend(resp_by_sub.get(s["id"], []))
        # responses that cover the comment without subreq ids (comment-level)
        if not ris:
            ris = [i for i, r in enumerate(responses) if isinstance(r, dict) and r.get("comment_id") == it["id"]]
        seen = set()
        for ri in ris:
            if ri in seen:
                continue
            seen.add(ri)
            r = responses[ri]
            L.append(f"**Response ({DECISION_LABEL.get(r.get('_decision'), r.get('_decision'))} · "
                     f"{TONE_LABEL.get(r.get('_tone'), r.get('_tone'))}; covers "
                     f"{', '.join(r.get('_subreqs') or [it['id']])}):**")
            L.append("")
            L.append(str(r.get("_text", "")))
            L.append("")
            eids = r.get("edit_ids") or []
            if eids:
                L.append("**Changes in the revised manuscript:**")
                for eid in eids:
                    a = edit_by_id.get(eid)
                    if not a:
                        continue
                    rl = a.get("revised_location") or {}
                    bl = a.get("baseline_location") or {}
                    if rl.get("status") == "deleted":
                        loc = f"deleted from {bl.get('paragraph_id')} (L{bl.get('line_start')}–{bl.get('line_end')}); " \
                              f"anchor after deletion: {(rl.get('anchor_after_delete') or {}).get('paragraph_id') or 'n/a'}"
                    else:
                        loc = f"§{rl.get('section') or bl.get('section')} · {rl.get('paragraph_id')} · L{rl.get('line_start')}–{rl.get('line_end')}"
                    L.append(f"- `{eid}` ({a.get('op')}) → {loc} — \"{(rl.get('quote') or a.get('after_preview') or '')[:160]}\"")
                L.append("")
            evids = r.get("evidence_ids") or []
            if evids:
                L.append("**Evidence:**")
                for evid in evids:
                    ev = evidence_by_id.get(evid)
                    if not ev:
                        continue
                    src = ev.get("source") or {}
                    srctxt = f" ({src.get('file')}{':' + str(src.get('line') or src.get('page')) if (src.get('line') or src.get('page')) else ''})" if src else ""
                    extra = f" — cannot do: {ev.get('cannot_do_reason')}" if ev.get("cannot_do_reason") else ""
                    L.append(f"- `{evid}` [{ev.get('status')}/{ev.get('type', 'other')}] {ev.get('description', '')}{srctxt}{extra}")
                L.append("")
            if r.get("anchor") and r.get("_anchor_loc"):
                al = r["_anchor_loc"]
                L.append(f"**Anchor:** §{al.get('section')} · {al.get('paragraph_id')} · L{al.get('line_start')}–{al.get('line_end')} — \"{al.get('quote', '')[:140]}\"")
                L.append("")
            if r.get("limitations"):
                L.append(f"**Limitations / open items:** {r['limitations']}")
                L.append("")
        # evidence items attached to this comment but not cited in responses
        loose = [ev for ev in evidence_items if ev.get("comment_id") == it["id"]
                 and not ev.get("sub_requirement_ids")]
        if loose:
            L.append("**Evidence register for this comment:**")
            for ev in loose:
                L.append(f"- `{ev.get('id')}` [{ev.get('status')}/{ev.get('type', 'other')}] {ev.get('description', '')}"
                         + (f" — cannot do: {ev.get('cannot_do_reason')}" if ev.get("cannot_do_reason") else ""))
            L.append("")
    L += ["---", "",
          "## Open items and human confirmation",
          ""]
    open_items = []
    for r in responses:
        if isinstance(r, dict) and r.get("limitations"):
            open_items.append(f"- {r.get('comment_id')} ({', '.join(r.get('_subreqs') or [])}): {r['limitations']}")
    for ev in evidence_items:
        if ev.get("status") in ("not_available", "planned", "partial"):
            open_items.append(f"- evidence {ev.get('id')} [{ev.get('status')}]: {ev.get('description', '')}"
                              + (f" — {ev.get('cannot_do_reason')}" if ev.get("cannot_do_reason") else ""))
    for w in warnings:
        if w.startswith(("W_FACT_", "W_CITATION_", "W_PARTIAL_")):
            open_items.append(f"- warning: {w}")
    L += open_items if open_items else ["- None declared."]
    L += ["", "## Files", "",
          "- `revised_manuscript.md` — editable revised manuscript (diff baseline shown in `change_map.md`)",
          "- `change_map.json` / `change_map.md` — per-edit baseline → revised locations (paragraph id, section, line range, quote)",
          "- `evidence.json` / `evidence_checklist.md` — evidence register with status and reasons where not available",
          "- `preserved_facts.json` — numbers/units/citations preserved or intentionally changed (with justification)",
          "- `version_ledger.json` — baseline/revised hashes and round record",
          "- `result.json` — case_id + every output_contract field", ""]
    (outdir / "response_letter.md").write_text("\n".join(L) + "\n", encoding="utf-8")

    # ---- evidence checklist -----------------------------------------------
    E = ["# Evidence checklist", "",
         f"Evidence items: {len(evidence_items)} · sub-requirements that need evidence: "
         f"{sum(1 for s in comments.get('flattened', []) if s.get('evidence_needed'))}", "",
         "| ID | Comment · sub-req | Type | Status | Description | Source | Cannot do / alternative |",
         "|---|---|---|---|---|---|---|"]
    for ev in evidence_items:
        src = ev.get("source") or {}
        srcs = ", ".join(f"{k}={v}" for k, v in src.items() if v not in (None, "")) if src else "—"
        subs = ev.get("sub_requirement_ids") or ([ev["sub_requirement_id"]] if ev.get("sub_requirement_id") else [])
        E.append(f"| {ev.get('id')} | {ev.get('comment_id', '')} {', '.join(subs)} | {ev.get('type', 'other')} | "
                 f"{ev.get('status')} | {str(ev.get('description', '')).replace('|', '/')} | {str(srcs).replace('|', '/')} | "
                 f"{str(ev.get('cannot_do_reason') or ev.get('alternative') or '—').replace('|', '/')} |")
    E += ["", "## Sub-requirements needing evidence", "",
          "| Sub-req | Requirement | Evidence type | Evidence items | Resolution |", "|---|---|---|---|---|"]
    for s in comments.get("flattened", []):
        if not s.get("evidence_needed"):
            continue
        refs = [ev.get("id") for ev in evidence_items if s["id"] in (ev.get("sub_requirement_ids") or [])]
        if not refs:
            refs = [ev.get("id") for ev in evidence_items if ev.get("comment_id") == s["comment_id"] and not ev.get("sub_requirement_ids")]
        ris = resp_by_sub.get(s["id"], [])
        decisions = sorted({responses[ri].get("_decision") for ri in ris if isinstance(responses[ri], dict)})
        res_txt = f"evidence: {', '.join(refs)}" if refs else f"response decision: {', '.join(decisions) or 'none'}"
        E.append(f"| {s['id']} | {s['text'][:130].replace('|', '/')} | {s.get('evidence_type') or '-'} | "
                 f"{', '.join(refs) or '—'} | {res_txt} |")
    (outdir / "evidence_checklist.md").write_text("\n".join(E) + "\n", encoding="utf-8")

    # ---- version ledger ---------------------------------------------------
    previous = jload(args.previous_ledger, None) if args.previous_ledger else None
    rounds = []
    prior_commitments = []
    if isinstance(previous, dict):
        rounds = list(previous.get("rounds") or [])
        for prev_round in rounds:
            for a in (prev_round.get("applied_edits") or []):
                quote = a.get("revised_quote") or ""
                retained = bool(quote) and norm(quote)[:80] in revised_norm
                prior_commitments.append({"round": prev_round.get("round"), "edit_id": a.get("id"),
                                          "anchor_quote": quote[:160],
                                          "status": "retained" if retained else "not_found_in_current_revised"})
        for pc in prior_commitments:
            if pc["status"] != "retained":
                warn("W_PRIOR_COMMITMENT", f"round {pc['round']} edit {pc['edit_id']} anchor no longer present in the current revised manuscript")
    ledger = {
        "skill": SKILL_VERSION,
        "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "baseline": {"file": "baseline.md", "sha256": tl.sha256_text(baseline), "paragraphs": len(base_index.get("paragraph_ids", []))},
        "revised": {"file": "revised_manuscript.md", "sha256": tl.sha256_text(revised), "paragraphs": len(rev_index.get("paragraph_ids", []))},
        "comments": {"items": comments.get("counts", {}).get("items"), "sub_requirements": comments.get("counts", {}).get("sub_requirements"),
                     "sha256": (comments.get("sha256") or sha256_of(work / "comments.json"))},
        "edits": {"total": len(edit_by_id) + len(failed_edits), "applied": len(edit_by_id), "failed": len(failed_edits),
                  "sha256": sha256_of(work / "edits.json")},
        "responses": {"count": len(responses), "sha256": sha256_of(args.responses or work / "responses.json")},
        "evidence_items": len(evidence_items),
        "rounds": rounds + [{
            "round": len(rounds) + 1,
            "baseline_sha256": tl.sha256_text(baseline),
            "revised_sha256": tl.sha256_text(revised),
            "applied_edits": [{"id": a["id"], "revised_quote": (a.get("revised_location") or {}).get("quote"),
                               "comment_ids": a.get("comment_ids") or []} for a in edit_by_id.values()],
            "responses": len(responses),
        }],
        "prior_commitments": prior_commitments,
    }
    (outdir / "version_ledger.json").write_text(json.dumps(ledger, ensure_ascii=False, indent=2), encoding="utf-8")

    # ---- preserved facts + changes.md -------------------------------------
    (outdir / "preserved_facts.json").write_text(json.dumps(preserved_facts, ensure_ascii=False, indent=2), encoding="utf-8")
    C = ["# Change log — revision summary", "",
         f"- Baseline sha256: `{tl.sha256_text(baseline)[:16]}` · Revised sha256: `{tl.sha256_text(revised)[:16]}`",
         f"- Edits applied: {len(edit_by_id)} · failed: {len(failed_edits)} · responses: {len(responses)} · "
         f"evidence items: {len(evidence_items)}", "",
         "## Edits", ""]
    for a in edit_by_id.values():
        rl = a.get("revised_location") or {}
        bl = a.get("baseline_location") or {}
        C.append(f"- **{a['id']}** ({a.get('op')}) — {a.get('reason', '')}")
        C.append(f"  - comments: {', '.join(a.get('comment_ids') or []) or '—'} · sub-reqs: {', '.join(a.get('sub_requirement_ids') or []) or '—'}")
        C.append(f"  - baseline: {bl.get('paragraph_id')} §{bl.get('section')} L{bl.get('line_start')}–{bl.get('line_end')}")
        C.append(f"  - revised: {rl.get('paragraph_id') or rl.get('status')} §{rl.get('section')} "
                 f"L{rl.get('line_start')}–{rl.get('line_end')} · verified={rl.get('verified')}")
        C.append(f"  - before → after: `{str(a.get('before_preview', ''))[:110]}` → `{str(a.get('after_preview', ''))[:110]}`")
    C += ["", "## Facts and citations", "",
          f"- Numeric facts preserved: {preserved_facts['summary']['preserved']}; changed with documentation: "
          f"{preserved_facts['summary']['changed_documented']}; changed without documentation: "
          f"{preserved_facts['summary']['changed_undocumented']}; unexplained missing: {preserved_facts['summary']['unexplained_missing']}",
          f"- Citation markers missing verbatim vs baseline: {len(missing_cites)}"]
    for c in changed:
        C.append(f"- changed fact `{c['key']}` by {', '.join(c.get('edit_ids') or [])}: facts_exception={c.get('facts_exception')}")
    for u in unexplained:
        C.append(f"- UNRESOLVED missing fact `{u['key']}` — context: {u['context'][:120]}")
    C += ["", "## Human confirmation / unresolved", ""]
    C += [f"- {o}" for o in open_items] if open_items else ["- None declared."]
    C += ["", "## Honest limits", "",
          "- This revision edits only the designated baseline text; it does not claim that new experiments were conducted, "
          "that the authors have approved the wording, or that a journal accepted the manuscript.",
          "- Comment text is quoted from the supplied comment summary; original reviewer correspondence was not accessed.",
          "- Items whose evidence is marked not_available/partial/planned are listed with reasons; they remain open."]
    (outdir / "changes.md").write_text("\n".join(C) + "\n", encoding="utf-8")

    # ---- result.json ------------------------------------------------------
    case, case_path = find_case(args.case_json, work, args.input)
    contract = case.get("output_contract") if isinstance(case, dict) else {}
    if not isinstance(contract, dict):
        contract = {}
    case_id = case.get("case_id") if isinstance(case, dict) else None
    deliverables = {
        "revised_manuscript": "revised_manuscript.md",
        "response_letter": "response_letter.md",
        "change_map_json": "change_map.json",
        "change_map_md": "change_map.md",
        "edit_results": "edit_results.json",
        "evidence": "evidence_checklist.md",
        "evidence_json": "evidence.json",
        "preserved_facts": "preserved_facts.json",
        "version_ledger": "version_ledger.json",
        "changes": "changes.md",
        "comments": "comments_parsed.json",
        "responses": "responses.json",
        "edit_manifest": "edit_manifest.json" if (work / "edits.json").exists() else None,
    }
    assigns = {}
    for a in args.assign:
        if "=" in a:
            k, v = a.split("=", 1)
            assigns[k.strip()] = v.strip()
    result = {"case_id": case_id, "status": "completed" if not errors else "incomplete"}
    for key in contract.keys():
        if key == "case_id":
            result["case_id"] = case_id
            continue
        result[key] = assigns.get(key) or map_contract_key(key, deliverables, case_id)
    for key, val in assigns.items():
        result[key] = val
    result.update({
        "deliverables": {k: v for k, v in deliverables.items() if v},
        "absolute_paths": {k: str(outdir / v) for k, v in deliverables.items() if v},
        "counts": {
            "comments": comments.get("counts", {}).get("items"),
            "sub_requirements": comments.get("counts", {}).get("sub_requirements"),
            "responses": len(responses),
            "edits_applied": len(edit_by_id),
            "edits_failed": len(failed_edits),
            "evidence_items": len(evidence_items),
            "anchors_verified": (change_map.get("stats") or {}).get("anchors_verified"),
        },
        "checks": {
            "all_subrequirements_covered": not any(e.startswith("E_COVERAGE") for e in errors),
            "all_edits_applied": len(failed_edits) == 0,
            "all_edit_anchors_verified": not unverified,
            "accepted_claims_backed_by_edits": not any(e.startswith("E_RESPONSE_NO_EDIT") for e in errors),
            "evidence_rules_passed": not any(e.startswith("E_EVIDENCE") for e in errors),
            "facts": preserved_facts["summary"],
            "gate": "PASS" if not errors else "FAIL",
        },
        "responses_summary": [{"comment_id": r.get("comment_id"), "sub_requirement_ids": r.get("_subreqs"),
                               "decision": r.get("_decision"), "tone": r.get("_tone"),
                               "edit_ids": r.get("edit_ids") or [], "evidence_ids": r.get("evidence_ids") or []}
                              for r in responses if isinstance(r, dict) and "_decision" in r],
        "uncertainty": [str(r.get("limitations")) for r in responses if isinstance(r, dict) and r.get("limitations")]
                       + [f"{w}" for w in warnings],
        "warnings": warnings,
        "errors": errors,
        "generated_at": ledger["generated_at"],
        "contract_source": str(case_path) if case_path else None,
    })
    (outdir / "result.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")

    print(f"files written: {len(list(outdir.iterdir()))} in {outdir}")
    for w in warnings:
        print("WARN:", w)
    for e in errors:
        print("ERROR:", e)
    print(f"FINALIZE {'PASS' if not errors else 'FAIL'} (comments={comments.get('counts', {}).get('items')}, "
          f"subreqs={comments.get('counts', {}).get('sub_requirements')}, responses={len(responses)}, "
          f"edits={len(edit_by_id)}, errors={len(errors)}, warnings={len(warnings)})")
    return 0 if not errors else 2


def sha256_of(path):
    p = Path(path)
    if not p.exists():
        return None
    return hashlib.sha256(p.read_bytes()).hexdigest()


if __name__ == "__main__":
    sys.exit(main())
