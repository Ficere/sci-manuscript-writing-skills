#!/usr/bin/env python3
"""Assemble the manuscript and evidence package under /app/output.

Writes: manuscript.md, manuscript.json, manuscript.docx (if python-docx), draft.json,
          evidence_map.json, preserved_facts.json, gaps.json, gap_report.md,
          change_log.json, version_boundary.json, compliance_checks.json, exceptions.json,
          result.json.
Citations: draft uses [@R1] / [@R1; @R2] markers; assembly renders the requested style
(numeric by default or author-year) from the provided reference registry only.
"""
from __future__ import annotations

import argparse
import json
import re
import shutil
import sys

sys.dont_write_bytecode = True
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import (  # noqa: E402
    PIPELINE_VERSION, extract_numbers, norm_text, number_forms, read_json, read_text, squash, short, write_json,
)

CITE_RE = re.compile(r"\[@([^\]]+)\]")
EXACT = {"case_id", "status", "deliverable", "preserved_facts", "evidence_map", "change_log", "version_boundary"}
ALIASES = {
    "manuscript": "deliverable", "draft": "deliverable", "paper": "deliverable", "target_artifact": "deliverable",
    "output": "deliverable", "primary_artifact": "deliverable", "final_manuscript": "deliverable",
    "source_map": "evidence_map", "claim_evidence_map": "evidence_map", "facts_map": "evidence_map",
    "sources": "evidence_map", "truth_map": "evidence_map", "evidence": "evidence_map",
    "changes": "change_log", "revision_log": "change_log", "changes_made": "change_log",
    "version": "version_boundary", "version_record": "version_boundary", "confirmations": "version_boundary",
    "gaps": "gaps", "missing": "gaps", "uncertainty": "gaps", "limitations": "gaps", "unresolved": "gaps",
    "citations": "citations", "citation_map": "citations", "reference_map": "citations",
    "references": "references", "reference_list": "references", "bibliography": "references",
    "sections": "sections", "section_map": "sections", "word_count": "stats", "statistics": "stats",
}


def entry_display(entry):
    """Render one reference entry as a readable string."""
    authors = entry.get("authors") or entry.get("author") or ""
    if isinstance(authors, list):
        authors = ", ".join(str(a) for a in authors)
    authors = re.sub(r"\s+", " ", str(authors)).strip()
    title = str(entry.get("title") or "").strip()
    venue = str(entry.get("venue") or entry.get("journal") or "").strip()
    year = str(entry.get("year") or "").strip()
    doi = str(entry.get("doi") or "").strip()
    parts = []
    if authors:
        parts.append(authors.rstrip(".") + ".")
    if title:
        parts.append(title.rstrip(".") + ".")
    if venue:
        parts.append(venue.rstrip(".") + ".")
    if year:
        parts.append(year + ".")
    if doi:
        parts.append("doi:" + doi)
    s = " ".join(parts).strip()
    if not s:
        raw = str(entry.get("raw") or "")
        if raw.startswith("@"):
            # BibTeX fallback
            fields = dict(re.findall(r"(\w+)\s*=\s*\{([^{}]*)\}", raw))
            s = " ".join(x for x in [fields.get("author", ""), fields.get("title", ""),
                                     fields.get("journal", fields.get("booktitle", "")),
                                     fields.get("year", ""), ("doi:" + fields.get("doi", "")) if fields.get("doi") else ""] if x)
        else:
            s = raw
    return s or entry.get("id")


def short_author(entry):
    authors = entry.get("authors") or entry.get("author") or ""
    if isinstance(authors, list):
        authors = authors[0] if authors else ""
    a = str(authors).split(" and ")[0].split(",")[0].strip()
    a = a.split(" ")[0] if a else "Anon"
    return a


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--work", default="/app/work")
    ap.add_argument("--out", default="/app/output")
    ap.add_argument("--no-docx", action="store_true")
    args = ap.parse_args()
    work = Path(args.work)
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    ctx = read_json(work / "case_context.json", {}) or {}
    mats = read_json(work / "materials.json", {}) or {}
    refs_data = read_json(work / "references.json", {}) or {}
    facts_data = read_json(work / "facts.json", {}) or {}
    draft = read_json(work / "draft.json", {}) or {}
    validation = read_json(work / "validation.json", {}) or {}
    case_id = str(ctx.get("case_id") or draft.get("case_id") or "unknown-case")
    by_id = refs_data.get("by_id", {}) or {}
    by_key = refs_data.get("by_key", {}) or {}
    style = str(ctx.get("citation_style") or "numeric")

    def resolve_key(k):
        k = str(k).strip().lstrip("@")
        if k in by_id:
            return k
        if k in by_key:
            return by_key[k]
        return None

    # ---------------- citation numbering / author-year rendering
    sections = [s for s in draft.get("sections", []) if isinstance(s, dict)]
    order = []
    usage = {}
    for si, sec in enumerate(sections, start=1):
        heading = str(sec.get("heading") or "")
        for pi, p in enumerate(sec.get("paragraphs") or [], start=1):
            if not isinstance(p, dict):
                continue
            txt = str(p.get("text") or "")
            loc = f"§{heading} ¶{pi}"
            for m in CITE_RE.finditer(txt):
                for raw in re.split(r"[;,]", m.group(1)):
                    rid = resolve_key(raw)
                    if rid and rid not in order:
                        order.append(rid)
                    if rid:
                        usage.setdefault(rid, []).append(loc)
            for k in (p.get("citations") or []):
                rid = resolve_key(k)
                if rid and rid not in order:
                    order.append(rid)
                if rid:
                    usage.setdefault(rid, []).append(loc)
            for c in (p.get("claims") or []):
                if isinstance(c, dict):
                    for k in (c.get("citations") or []):
                        rid = resolve_key(k)
                        if rid and rid not in order:
                            order.append(rid)
                        if rid:
                            usage.setdefault(rid, []).append(loc)
    num_of = {rid: i + 1 for i, rid in enumerate(order)}
    alpha_order = sorted(order, key=lambda rid: (short_author(by_id.get(rid, {})).lower(),
                                                  str(by_id.get(rid, {}).get("year") or "")))

    def citation_label(rid):
        e = by_id.get(rid, {})
        if style == "author_year":
            return f"{short_author(e)}, {e.get('year') or 'n.d.'}"
        return str(num_of.get(rid, "?"))

    def replace_markers(text):
        def repl(m):
            ids = []
            for raw in re.split(r"[;,]", m.group(1)):
                rid = resolve_key(raw)
                if rid:
                    ids.append(rid)
            if not ids:
                return m.group(0)
            if style == "author_year":
                return "(" + "; ".join(citation_label(r) for r in ids) + ")"
            nums = sorted(num_of.get(r, 0) for r in ids)
            return "[" + ", ".join(str(n) for n in nums) + "]"
        return CITE_RE.sub(repl, text)

    # ---------------- evidence resolution helpers
    para_by_id = {p["id"]: p for p in mats.get("paragraphs", [])}
    table_by_id = {t["id"]: t for t in mats.get("tables", [])}
    fact_by_id = {f["id"]: f for f in facts_data.get("facts", [])}
    fig_by_id = {f["id"]: f for f in mats.get("figures", [])}
    src_by_id = {s["id"]: s for s in mats.get("sources", [])}
    para_by_id.update({f["id"]: f for f in mats.get("figures", [])})

    def resolve_evidence(ref):
        if isinstance(ref, dict):
            return resolve_evidence(ref.get("ref") or ref.get("id") or ref.get("quote") or "")
        r = str(ref or "").strip()
        if not r:
            return {"ref": r, "kind": "empty"}
        if r in para_by_id:
            p = para_by_id[r]
            return {"ref": r, "kind": "paragraph", "locator": p.get("locator"), "source": p.get("source_relpath"),
                    "excerpt": short(p.get("text", ""), 180)}
        if r in table_by_id:
            t = table_by_id[r]
            return {"ref": r, "kind": "table", "locator": t.get("locator"), "source": t.get("source_relpath"),
                    "excerpt": f"{t.get('name')}: {', '.join(t.get('columns', []))} ({len(t.get('rows', []))} rows)"}
        if r in fact_by_id:
            f = fact_by_id[r]
            return {"ref": r, "kind": "fact", "value": f.get("raw"), "context": f.get("context"),
                    "locator": f.get("locator"), "source": f.get("source_relpath")}
        if r in by_id:
            e = by_id[r]
            return {"ref": r, "kind": "reference", "locator": e.get("locator"), "citation": entry_display(e)[:200]}
        if r in fig_by_id:
            f = fig_by_id[r]
            return {"ref": r, "kind": "image", "locator": f.get("relpath"), "label": f.get("label")}
        if r in src_by_id:
            s = src_by_id[r]
            return {"ref": r, "kind": "source", "locator": s.get("relpath")}
        return {"ref": r, "kind": "quote", "excerpt": short(r, 160)}

    # ---------------- render sections
    body_blocks = []
    section_records = []
    figure_blocks = []
    table_blocks = []

    def render_figures():
        blocks = []
        for f in [x for x in (draft.get("figures") or []) if isinstance(x, dict)]:
            label = norm_text(str(f.get("label") or "Fig. 1"))
            caption = norm_text(str(f.get("caption") or ""))
            image = f.get("image")
            if not image and f.get("from_figure"):
                src_fig = fig_by_id.get(str(f["from_figure"]))
                if src_fig:
                    image = src_fig.get("path")
            if not image:
                # try matching a material figure by label
                for mf in mats.get("figures", []):
                    if mf.get("label") and squash(mf.get("label")) == squash(label):
                        image = mf.get("path")
                        break
            lines = []
            if image and Path(str(image)).exists():
                fig_dir = out / "figures"
                fig_dir.mkdir(exist_ok=True)
                ext = Path(str(image)).suffix.lower() or ".png"
                fname = re.sub(r"[^A-Za-z0-9]+", "_", label).strip("_") + ext
                try:
                    shutil.copyfile(str(image), str(fig_dir / fname))
                    rel = f"figures/{fname}"
                    lines.append(f"![{label}. {caption}]({rel})")
                    image_written = rel
                except Exception:
                    lines.append(f"**{label}.** {caption}")
                    image_written = None
            else:
                lines.append(f"**{label}.** {caption}")
                image_written = None
            blocks.append({"kind": "figure", "label": label, "caption": caption, "image": image_written,
                           "text": "\n".join(lines), "raw": lines[0] if lines else ""})
        return blocks

    def render_tables():
        blocks = []
        for t in [x for x in (draft.get("tables") or []) if isinstance(x, dict)]:
            label = norm_text(str(t.get("label") or "Table 1"))
            caption = norm_text(str(t.get("caption") or ""))
            cols = t.get("columns")
            rows = t.get("rows")
            if t.get("from_table") and str(t["from_table"]) in table_by_id:
                mt = table_by_id[str(t["from_table"])]
                cols = cols or mt.get("columns") or []
                rows = rows or [list(r) for r in mt.get("rows") or []]
            cols = [str(c) for c in (cols or [])]
            rows = [list(r) for r in (rows or [])]
            if not cols and rows:
                cols = [str(c) for c in rows[0]]
                rows = rows[1:]
            if not cols:
                continue
            ncol = max([len(cols)] + [len(r) for r in rows])
            cols = cols + [""] * (ncol - len(cols))
            def esc(x):
                return str(x).replace("|", "/").replace("\n", " ")
            md = [f"**{label}.** {caption}", "", "| " + " | ".join(esc(c) for c in cols) + " |",
                  "| " + " | ".join("---" for _ in cols) + " |"]
            for r in rows:
                r = r + [""] * (ncol - len(r))
                md.append("| " + " | ".join(esc(c) for c in r[:ncol]) + " |")
            blocks.append({"kind": "table", "label": label, "caption": caption, "columns": cols,
                           "rows": rows, "text": "\n".join(md), "raw": "\n".join(md)})
        return blocks

    figure_blocks = render_figures()
    table_blocks = render_tables()

    # place visuals after Results (or before References if no Results)
    place_after_role = "results"
    placed = False
    md_lines = [f"# {norm_text(draft.get('title') or case_id)}", ""]
    author_line = draft.get("authors")
    if author_line:
        if isinstance(author_line, list):
            author_line = ", ".join(str(a) for a in author_line)
        md_lines.append(f"*{norm_text(str(author_line))}*")
        md_lines.append("")

    for si, sec in enumerate(sections, start=1):
        heading = norm_text(str(sec.get("heading") or f"Section {si}"))
        role = squash(sec.get("role") or heading)
        if re.search(r"references|bibliography|参考文献", role):
            continue
        md_lines.append(f"## {heading}")
        md_lines.append("")
        paras_out = []
        for pi, p in enumerate(sec.get("paragraphs") or [], start=1):
            if not isinstance(p, dict):
                continue
            raw_text = norm_text(str(p.get("text") or ""))
            rendered = replace_markers(raw_text)
            md_lines.append(rendered)
            md_lines.append("")
            evidence = [resolve_evidence(e) for e in (p.get("evidence") or [])]
            claims_out = []
            for c in (p.get("claims") or []):
                if isinstance(c, dict):
                    claims_out.append({
                        "text": c.get("text"),
                        "evidence": [resolve_evidence(e) for e in (c.get("evidence") or [])],
                        "citations": [resolve_key(k) or k for k in (c.get("citations") or [])],
                        "numbers": c.get("numbers") or [],
                    })
            paras_out.append({"index": pi, "raw_text": raw_text, "rendered_text": rendered,
                              "evidence": evidence, "claims": claims_out,
                              "citations": [resolve_key(k) or k for k in (p.get("citations") or [])]})
        section_records.append({"heading": heading, "role": role,
                                "roles": [squash(x) for x in [role]],
                                "paragraphs": paras_out,
                                "figures": [], "tables": []})
        if not placed and re.search(r"results|结果", role):
            for fb in figure_blocks:
                md_lines.append(fb["text"])
                md_lines.append("")
            for tb in table_blocks:
                md_lines.append(tb["text"])
                md_lines.append("")
            section_records[-1]["figures"] = [f["label"] for f in figure_blocks]
            section_records[-1]["tables"] = [t["label"] for t in table_blocks]
            placed = True

    # gaps section (author confirmation)
    gaps = [g for g in (draft.get("gaps") or []) if isinstance(g, dict)]
    if gaps:
        md_lines.append("## Gaps and items requiring author confirmation")
        md_lines.append("")
        for g in gaps:
            md_lines.append(f"- **{norm_text(str(g.get('item') or 'item'))}**: {norm_text(str(g.get('reason') or ''))}"
                            + (" *(author input needed)*" if g.get("needs_author_input") else ""))
        md_lines.append("")

    # references
    if order:
        md_lines.append("## References")
        md_lines.append("")
        if style == "author_year":
            for idx, rid in enumerate(alpha_order, start=1):
                e = by_id.get(rid, {})
                md_lines.append(f"{idx}. {entry_display(e)}")
        else:
            for rid in order:
                e = by_id.get(rid, {})
                md_lines.append(f"{num_of[rid]}. {entry_display(e)}")
        md_lines.append("")

    manuscript_md = "\n".join(md_lines).rstrip() + "\n"
    (out / "manuscript.md").write_text(manuscript_md, encoding="utf-8")

    # ---------------- fact usage / evidence map
    numbers_by_form = {}
    for f in facts_data.get("facts", []):
        for form in number_forms(f.get("raw", "")):
            numbers_by_form.setdefault(form, f)
    used_facts = []
    seen_fact = set()
    evidence_map_sections = []
    for sec, rec in zip([s for s in sections if not re.search(r"references|bibliography|参考文献", squash(s.get("role") or s.get("heading") or ""))],
                        section_records):
        heading = rec["heading"]
        para_map = []
        for p in rec["paragraphs"]:
            used = []
            for tok in extract_numbers(re.sub(r"\[@[^\]]+\]", " ", p["raw_text"])):
                for form in number_forms(tok["raw"]):
                    f = numbers_by_form.get(form)
                    if f:
                        used.append({"value": tok["raw"], "fact": f["id"], "context": f.get("context"),
                                     "locator": f.get("locator"), "source": f.get("source_relpath")})
                        if f["id"] not in seen_fact:
                            seen_fact.add(f["id"])
                            used_facts.append(f)
                        break
            para_map.append({"section": heading, "paragraph": p["index"], "text": p["raw_text"],
                             "rendered_text": p["rendered_text"], "evidence": p["evidence"],
                             "claims": p["claims"], "facts": used})
        evidence_map_sections.append({"section": heading, "role": rec["role"], "paragraphs": para_map})
    # captions numbers
    for fb in figure_blocks:
        for tok in extract_numbers(fb.get("caption") or ""):
            for form in number_forms(tok["raw"]):
                f = numbers_by_form.get(form)
                if f and f["id"] not in seen_fact:
                    seen_fact.add(f["id"])
                    used_facts.append(f)
                break
    citations_map = [{"id": rid, "key": by_id.get(rid, {}).get("key"),
                      "citation": entry_display(by_id.get(rid, {})),
                      "year": by_id.get(rid, {}).get("year"), "doi": by_id.get(rid, {}).get("doi"),
                      "used_in": usage.get(rid, []),
                      "number": num_of.get(rid)} for rid in order]
    figure_map = []
    for f, fb in zip([x for x in (draft.get("figures") or []) if isinstance(x, dict)], figure_blocks):
        src = f.get("source") or []
        src = src if isinstance(src, list) else [src]
        figure_map.append({"label": f.get("label"), "caption": f.get("caption"),
                           "source": [resolve_evidence(s) for s in src],
                           "image": fb.get("image"), "material_figure": f.get("from_figure")})
    table_map = []
    for t, tb in zip([x for x in (draft.get("tables") or []) if isinstance(x, dict)], table_blocks):
        src = t.get("source") or []
        src = src if isinstance(src, list) else [src]
        table_map.append({"label": t.get("label"), "caption": t.get("caption"),
                          "source": [resolve_evidence(s) for s in src],
                          "from_table": t.get("from_table"), "rows": len(tb.get("rows") or [])})
    evidence_map = {
        "case_id": case_id,
        "title": norm_text(draft.get("title") or ""),
        "sections": evidence_map_sections,
        "citations": citations_map,
        "figures": figure_map,
        "tables": table_map,
        "gaps": gaps,
        "policy": "Every factual claim/paragraph carries evidence locators into the provided materials; "
                  "every number is checked against material facts; every citation comes from the provided "
                  "reference registry; no external literature, data or new facts were added.",
    }
    write_json(out / "evidence_map.json", evidence_map)

    preserved = {
        "policy": "No number, citation or reference outside the provided materials/reference list. "
                  "The manuscript reports only values present in materials; missing information is listed as gaps.",
        "manuscript_sha256": None,
        "numbers_used": [{"value": f.get("raw"), "context": short(f.get("context") or "", 160),
                          "locator": f.get("locator"), "source": f.get("source_relpath")} for f in used_facts],
        "numbers_used_count": len(used_facts),
        "citations_used": [{"id": c["id"], "citation": c["citation"], "doi": c["doi"]} for c in citations_map],
        "gaps": gaps,
        "no_external_sources": True,
    }
    write_json(out / "preserved_facts.json", preserved)

    # ---------------- gaps, change log, version boundary
    write_json(out / "gaps.json", {"case_id": case_id, "gaps": gaps})
    gap_md = [f"# Gaps and author confirmations — {case_id}", ""]
    if gaps:
        for g in gaps:
            gap_md.append(f"- **{norm_text(str(g.get('item') or 'item'))}**: {norm_text(str(g.get('reason') or ''))}"
                          + (" *(author input needed)*" if g.get("needs_author_input") else ""))
    else:
        gap_md.append("No gaps declared in draft.json (draft.gaps is empty).")
    (out / "gap_report.md").write_text("\n".join(gap_md) + "\n", encoding="utf-8")

    change_log = {
        "case_id": case_id,
        "mode": "generated_from_provided_materials",
        "manuscript_modified": True,
        "applied_changes": [
            {"file": "manuscript.md", "action": "rendered from draft.json (sections in draft order; [@R#] markers "
                                               f"rendered as {style} citations; figures/tables placed after Results; References "
                                               "generated from the provided registry)"}
        ],
        "sections_written": [{"heading": s["heading"], "role": s["role"]} for s in section_records],
        "citations_rendered": {"style": style, "cited": [c["id"] for c in citations_map],
                               "registry_size": len(by_id)},
        "figures_included": [f["label"] for f in figure_map],
        "tables_included": [t["label"] for t in table_map],
        "gaps": gaps,
        "not_done": ["No external literature search; only provided reference entries are cited.",
                     "No new data, experiments or numbers; all values trace to materials.",
                     "No invented funding/ethics/conflict statements; missing items are gaps."],
    }
    write_json(out / "change_log.json", change_log)

    boundary = {
        "case_id": case_id,
        "source_materials": [s.get("relpath") for s in mats.get("sources", [])],
        "citation_style": style,
        "required_sections": ctx.get("required_sections"),
        "word_limit": ctx.get("word_limit"),
        "abstract_word_limit": ctx.get("abstract_word_limit"),
        "author_confirmations": [{"item": g.get("item"), "reason": g.get("reason")} for g in gaps],
        "not_covered": ["External fact-checking / literature search (offline)", "New experiments or data",
                        "Journal-specific formatting beyond the requested citation style and section template",
                        "Peer review of scientific validity"],
        "limitations": ["The manuscript is generated from the provided materials only; if a required fact is absent "
                        "from the materials it is recorded as a gap rather than filled in.",
                        "Evidence mapping relies on the Agent-provided draft.json claims/evidence; ambiguous source "
                        "statements may need author review.",
                        "Figure images are included only when provided in the materials; otherwise the figure is "
                        "caption-only and flagged."],
    }
    write_json(out / "version_boundary.json", boundary)

    # ---------------- exceptions / compliance
    exceptions = []

    def add_exc(code, severity, message, detail="", action="", dedupe_code=False):
        if any((e["code"], e["message"]) == (code, message) for e in exceptions):
            return
        if dedupe_code and any(e["code"] == code for e in exceptions):
            return
        exceptions.append({"code": code, "severity": severity, "message": message, "detail": detail, "action": action})

    checks = validation.get("checks", []) or []
    for c in checks:
        if c.get("status") == "warn":
            code = {
                "V11b_allow_numbers": "ALLOWED_NUMBER", "V12b_visual_coverage": "VISUALS_UNUSED",
                "V14_word_limit": "WORD_LIMIT_WARN", "V16_language": "LANGUAGE_WARN",
                "V17_abstract": "ABSTRACT_MISSING", "V10_reference_registry": "NO_REFERENCE_REGISTRY",
            }.get(c.get("id"), "VALIDATION_WARN")
            add_exc(code, "warn", f"{c.get('id')}: {c.get('detail', '')}", dedupe_code=True)
    for w in (ctx.get("warnings") or []):
        add_exc("DISCOVERY_WARNING", "warn", w)
    for w in (mats.get("warnings") or []):
        add_exc("MATERIAL_WARNING", "warn", w)
    for fm in figure_map:
        if not fm.get("image"):
            add_exc("FIGURE_IMAGE_UNAVAILABLE", "warn",
                    f"figure {fm.get('label')} is caption-only (no image in materials or draft)", dedupe_code=False)
    if gaps:
        add_exc("GAPS_DECLARED", "info", f"{len(gaps)} item(s) require author confirmation / were missing from materials",
                detail="; ".join(str(g.get("item")) for g in gaps[:8]))
    if not checks:
        add_exc("NO_VALIDATION", "warn", "validation.json missing; run validate.py before assemble.py")
    n_fail = sum(1 for c in checks if c.get("status") == "fail")
    degraded = any(e["severity"] in ("warn", "error") for e in exceptions)
    status = "failed" if n_fail else ("partial" if degraded else "ok")
    if not (out / "manuscript.md").exists():
        status = "failed" if status != "failed" else status
        add_exc("ARTIFACT_MISSING", "error", "manuscript.md was not written")
    write_json(out / "exceptions.json", {"case_id": case_id, "exceptions": exceptions})
    compliance = [{"id": c.get("id"), "check": c.get("name"), "status": c.get("status"),
                   "detail": c.get("detail", "")} for c in checks]
    write_json(out / "compliance_checks.json", {"case_id": case_id, "checks": compliance})

    # ---------------- optional DOCX
    docx_written = None
    if not args.no_docx:
        try:
            from docx import Document  # type: ignore
            doc = Document()
            doc.add_heading(norm_text(draft.get("title") or case_id), level=0)
            for sec in sections:
                heading = norm_text(str(sec.get("heading") or ""))
                if re.search(r"references|bibliography|参考文献", squash(sec.get("role") or heading)):
                    continue
                doc.add_heading(heading, level=1)
                for p in sec.get("paragraphs") or []:
                    if isinstance(p, dict):
                        doc.add_paragraph(replace_markers(norm_text(str(p.get("text") or ""))))
            if figure_blocks:
                doc.add_heading("Figures", level=1)
                for fb in figure_blocks:
                    if fb.get("image") and (out / fb["image"]).exists():
                        try:
                            doc.add_picture(str(out / fb["image"]), width=None)
                        except Exception:
                            pass
                    doc.add_paragraph(f"{fb['label']}. {fb['caption']}")
            if table_blocks:
                doc.add_heading("Tables", level=1)
                for tb in table_blocks:
                    doc.add_paragraph(f"{tb['label']}. {tb['caption']}")
                    cols = tb.get("columns") or []
                    rows = tb.get("rows") or []
                    if cols:
                        table = doc.add_table(rows=1 + len(rows), cols=len(cols))
                        for ci, cval in enumerate(cols):
                            table.cell(0, ci).text = str(cval)
                        for ri, row in enumerate(rows, start=1):
                            for ci in range(len(cols)):
                                table.cell(ri, ci).text = str(row[ci]) if ci < len(row) else ""
            if gaps:
                doc.add_heading("Gaps and items requiring author confirmation", level=1)
                for g in gaps:
                    doc.add_paragraph(f"{g.get('item')}: {g.get('reason')}", style=None)
            if order:
                doc.add_heading("References", level=1)
                alist = alpha_order if style == "author_year" else order
                for idx, rid in enumerate(alist, start=1):
                    prefix = "" if style == "author_year" else f"[{num_of[rid]}] "
                    doc.add_paragraph(prefix + entry_display(by_id.get(rid, {})))
            doc.save(str(out / "manuscript.docx"))
            docx_written = "manuscript.docx"
        except Exception as exc:
            add_exc("DOCX_NOT_RENDERED", "info", f"python-docx unavailable/failed: {str(exc)[:120]}",
                    action="manuscript.md is the editable deliverable; install python-docx to also get DOCX")
            write_json(out / "exceptions.json", {"case_id": case_id, "exceptions": exceptions})
    if docx_written:
        change_log["applied_changes"].append({"file": docx_written, "action": "DOCX rendering of the same manuscript"})
        write_json(out / "change_log.json", change_log)

    # ---------------- manuscript.json
    manuscript_json = {
        "case_id": case_id,
        "title": norm_text(draft.get("title") or ""),
        "citation_style": style,
        "sections": section_records,
        "figures": figure_map,
        "tables": table_map,
        "references": citations_map,
        "gaps": gaps,
        "stats": validation.get("stats", {}),
        "status": status,
    }
    write_json(out / "manuscript.json", manuscript_json)
    if (work / "draft.json").exists():
        shutil.copyfile(work / "draft.json", out / "draft.json")

    # ---------------- result.json
    cmap = {
        "case_id": case_id,
        "status": status,
        "deliverable": "manuscript.md",
        "preserved_facts": preserved,
        "evidence_map": evidence_map,
        "change_log": change_log,
        "version_boundary": boundary,
        "gaps": gaps,
        "citations": citations_map,
        "references": [{"id": c["id"], "citation": c["citation"]} for c in citations_map],
        "sections": [{"heading": s["heading"], "role": s["role"]} for s in section_records],
        "stats": validation.get("stats", {}),
    }
    contract = list(ctx.get("output_contract_fields") or ["case_id", "status", "deliverable", "preserved_facts",
                                                         "evidence_map", "change_log", "version_boundary"])
    agent_meta = read_json(work / "agent_meta.json", {}) or {}
    result, unmapped = {}, []
    for key in contract:
        if key in EXACT:
            result[key] = cmap[key]
            continue
        alias = ALIASES.get(key.lower())
        if alias and alias in cmap:
            result[key] = cmap[alias]
        elif key in agent_meta:
            result[key] = agent_meta[key]
        else:
            result[key] = None
            unmapped.append(key)
    for key in ("case_id", "status", "deliverable", "preserved_facts", "evidence_map", "change_log",
                "version_boundary"):
        result.setdefault(key, cmap[key])
    if unmapped:
        for k in unmapped:
            add_exc("UNMAPPED_CONTRACT_FIELD", "warn", f"output_contract field {k!r} has no automatic mapping; "
                                                       "value set to null", action="add it to work/agent_meta.json")
        write_json(out / "exceptions.json", {"case_id": case_id, "exceptions": exceptions})
        result["exceptions"] = exceptions
        if status == "ok":
            status = "partial"
    result.update({
        "pipeline_version": PIPELINE_VERSION,
        "case_id": case_id,
        "status": status,
        "deliverable": "manuscript.md",
        "deliverable_files": ["manuscript.md"] + ([docx_written] if docx_written else []) + ["manuscript.json",
                            "draft.json", "evidence_map.json", "preserved_facts.json", "gap_report.md",
                            "gaps.json", "change_log.json", "version_boundary.json"],
        "artifacts": {
            "manuscript_md": "manuscript.md", "manuscript_docx": docx_written,
            "manuscript_json": "manuscript.json", "draft": "draft.json",
            "evidence_map": "evidence_map.json", "preserved_facts": "preserved_facts.json",
            "change_log": "change_log.json", "version_boundary": "version_boundary.json",
            "gaps": "gaps.json", "gap_report": "gap_report.md",
            "compliance_checks": "compliance_checks.json", "exceptions": "exceptions.json",
        },
        "summary": {
            "title": norm_text(draft.get("title") or ""),
            "sections": [s["heading"] for s in section_records],
            "body_words": validation.get("stats", {}).get("body_words"),
            "abstract_words": validation.get("stats", {}).get("abstract_words"),
            "citations": len(citations_map), "figures": len(figure_map), "tables": len(table_map),
            "numbers_used": preserved["numbers_used_count"],
            "gaps": len(gaps),
            "checks_pass": sum(1 for c in checks if c.get("status") == "pass"),
            "checks_warn": sum(1 for c in checks if c.get("status") == "warn"),
            "checks_fail": n_fail,
        },
    })
    write_json(out / "result.json", result)
    print(json.dumps({
        "case_id": case_id, "status": status, "title": result["summary"]["title"],
        "body_words": result["summary"]["body_words"], "abstract_words": result["summary"]["abstract_words"],
        "citations": len(citations_map), "figures": len(figure_map), "tables": len(table_map),
        "gaps": len(gaps), "checks": {"pass": result["summary"]["checks_pass"],
                                      "warn": result["summary"]["checks_warn"], "fail": n_fail},
        "docx": docx_written, "outputs": sorted(p.name for p in out.iterdir() if p.is_file()),
    }, ensure_ascii=False, indent=2))
    return 0 if status != "failed" else 2


if __name__ == "__main__":
    raise SystemExit(main())
