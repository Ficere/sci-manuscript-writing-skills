#!/usr/bin/env python3
"""Validate draft.json against research materials and the writing rubric.

Hard gates: required sections/order; every body paragraph has resolvable evidence; claims are
verbatim and carry evidence; every number traces to a material fact; every citation exists in
the provided reference registry (no new DOI); figures/tables exist and are sourced; abstract /
results / conclusion numbers are consistent; word limits; no placeholders; gaps declared.
"""
from __future__ import annotations

import argparse
import json
import re
import sys

sys.dont_write_bytecode = True
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import (  # noqa: E402
    extract_numbers, norm_number, norm_text, number_forms, read_json, read_text, squash, write_json,
)

ROLE_ALIASES = [
    ("abstract", [r"abstract", r"summary", r"摘要"]),
    ("introduction", [r"introduction", r"background", r"引言", r"前言", r"背景"]),
    ("related_work", [r"related work", r"literature review", r"相关工作", r"文献综述"]),
    ("methods", [r"methods?", r"materials and methods", r"methodology", r"methods and materials",
                 r"experimental procedures?", r"方法", r"材料与方法", r"研究方法"]),
    ("results", [r"results?", r"findings", r"结果"]),
    ("discussion", [r"discussion", r"讨论"]),
    ("conclusion", [r"conclusions?", r"concluding remarks", r"结论"]),
    ("limitations", [r"limitations?", r"局限", r"不足"]),
    ("references", [r"references", r"bibliography", r"参考文献"]),
    ("data_availability", [r"data availability", r"data and code availability", r"数据可用性"]),
    ("funding", [r"funding", r"financial support", r"基金"]),
    ("conflicts", [r"conflicts? of interest", r"competing interests", r"declaration of competing interest",
                   r"利益冲突"]),
    ("author_contributions", [r"author contributions?", r"作者贡献"]),
    ("ethics", [r"ethics", r"ethical approval", r"伦理"]),
    ("acknowledgements", [r"acknowledg(?:e)?ments?", r"致谢"]),
    ("keywords", [r"keywords?", r"关键词"]),
    ("other", []),
]
REQUIRED_ALIASES = {
    "abstract": "abstract", "introduction": "introduction", "methods": "methods", "results": "results",
    "discussion": "discussion", "conclusion": "conclusion", "references": "references",
    "data availability": "data_availability", "funding": "funding", "conflicts of interest": "conflicts",
    "author contributions": "author_contributions", "ethics": "ethics",
    "acknowledgements": "acknowledgements", "limitations": "limitations", "related work": "related_work",
    "literature review": "related_work", "keywords": "keywords",
}
DECL_ROLES = {"data_availability", "funding", "conflicts", "author_contributions", "ethics", "acknowledgements"}
CORE_ORDER = ["abstract", "introduction", "related_work", "methods", "results", "discussion",
              "conclusion", "limitations"]
PLACEHOLDER_RE = re.compile(r"\b(lorem ipsum|todo|tbd|placeholder|\[citation needed\]|\[insert[^\]]*\]|\{\{[^}]+\}\})\b", re.I)
GAP_RE = re.compile(r"(?:not|no)\s+(?:reported|provided|specified|available|described|included)|"
                    r"not\s+mentioned|未(?:提供|报告|说明|给出|包含)|材料中(?:未|没有)|无法从(?:提供)?材料", re.I)
CITE_RE = re.compile(r"\[@([^\]]+)\]")
FIG_REF_RE = re.compile(r"\b(?:Fig(?:ure)?s?\.?|Table)\s*(\d+[A-Za-z]?)", re.I)


class Checks:
    def __init__(self):
        self.items = []

    def add(self, cid, name, status, detail=""):
        self.items.append({"id": cid, "name": name, "status": status, "detail": detail})

    def ok(self, cid, name, detail=""):
        self.add(cid, name, "pass", detail)

    def warn(self, cid, name, detail=""):
        self.add(cid, name, "warn", detail)

    def fail(self, cid, name, detail=""):
        self.add(cid, name, "fail", detail)

    def summary(self):
        c = {"pass": 0, "warn": 0, "fail": 0}
        for it in self.items:
            c[it["status"]] = c.get(it["status"], 0) + 1
        return {"counts": c, "status": "failed" if c["fail"] else ("partial" if c["warn"] else "ok")}


def nlabel(x):
    t = norm_text(x or "").lower()
    t = t.replace("figure", "fig").replace("table", "tab")
    t = re.sub(r"[.\s]+", " ", t).strip()
    return t


def strip_structural(text):
    t = CITE_RE.sub(" ", str(text or ""))
    t = re.sub(r"\b(?:Fig(?:ure)?s?\.?|Tables?|Tab\.?|Sections?|Sec\.|Step|Ref\.?)\s*\d+[A-Za-z]?", " ", t, flags=re.I)
    t = re.sub(r"\[\d+(?:\s*[,\-–]\s*\d+)*\]", " ", t)
    t = re.sub(r"\bpp?\.\s*\d+", " ", t)
    return t


def section_role(heading):
    h = squash(re.sub(r"[_\-]+", " ", str(heading or "")))
    if not h:
        return "other"
    for role, pats in ROLE_ALIASES:
        for pat in pats:
            if re.search(pat, h):
                return role
    return "other"


def split_section_roles(heading):
    """A combined heading such as 'Results and Discussion' matches several roles."""
    roles = [section_role(heading)]
    h = squash(heading or "")
    if "results" in h and "discussion" in h:
        roles = ["results", "discussion"]
    if "methods" in h and "results" in h:
        roles = ["methods", "results"]
    return roles


def words(text):
    return len(re.findall(r"[A-Za-z0-9\u4e00-\u9fff]+", text or ""))


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--work", default="/app/work")
    args = ap.parse_args()
    work = Path(args.work)
    ctx = read_json(work / "case_context.json", {}) or {}
    mats = read_json(work / "materials.json", {}) or {}
    refs_data = read_json(work / "references.json", {}) or {}
    facts_data = read_json(work / "facts.json", {}) or {}
    draft = read_json(work / "draft.json")
    checks = Checks()

    if not isinstance(draft, dict) or not isinstance(draft.get("sections"), list) or not draft["sections"]:
        checks.fail("V01_draft", "draft.json present with title and sections",
                    "work/draft.json missing, malformed or has no sections")
        write_json(work / "validation.json", {"checks": checks.items, "summary": checks.summary()})
        print(json.dumps({"status": "failed", "failed": [c["id"] + ": " + c["detail"] for c in checks.items]}, ensure_ascii=False))
        return 2
    checks.ok("V01_draft", "draft.json present with title and sections", f"{len(draft['sections'])} sections")

    case_id = str(ctx.get("case_id"))
    if str(draft.get("case_id")) != case_id:
        checks.fail("V02_case_id", "draft.case_id matches the input", f"{draft.get('case_id')!r} != {case_id!r}")
    else:
        checks.ok("V02_case_id", "draft.case_id matches the input", case_id)

    title = str(draft.get("title") or "").strip()
    placeholder_hits = []
    if len(title) < 8:
        placeholder_hits.append("title missing or too short")
    if PLACEHOLDER_RE.search(title):
        placeholder_hits.append("placeholder text in title")
    all_text_parts = []
    sections = []
    for si, sec in enumerate(draft["sections"], start=1):
        if not isinstance(sec, dict):
            placeholder_hits.append(f"section {si} is not an object")
            continue
        heading = str(sec.get("heading") or "").strip()
        if not heading:
            placeholder_hits.append(f"section {si} has no heading")
        roles = split_section_roles(heading)
        if (not roles or roles == ["other"]) and sec.get("role"):
            roles = split_section_roles(sec.get("role"))
        paragraphs = sec.get("paragraphs") or []
        for pi, p in enumerate(paragraphs, start=1):
            if not isinstance(p, dict):
                placeholder_hits.append(f"§{heading} ¶{pi} is not an object")
                continue
            txt = str(p.get("text") or "").strip()
            if not txt:
                placeholder_hits.append(f"§{heading} ¶{pi} is empty")
            if PLACEHOLDER_RE.search(txt):
                placeholder_hits.append(f"§{heading} ¶{pi} contains placeholder text")
            all_text_parts.append(txt)
        sections.append({"heading": heading, "roles": roles, "paragraphs": paragraphs, "index": si,
                         "words": sum(words(p.get("text", "")) for p in paragraphs if isinstance(p, dict))})
    if placeholder_hits:
        checks.fail("V03_title_placeholders", "title present and no placeholder text anywhere", "; ".join(placeholder_hits[:8]))
    else:
        checks.ok("V03_title_placeholders", "title present and no placeholder text anywhere", title[:80])

    # map roles -> sections
    role_to_sections = {}
    for sec in sections:
        for r in sec["roles"]:
            role_to_sections.setdefault(r, []).append(sec)
    # required sections
    req = list(ctx.get("required_sections") or [])
    missing_reqs = []
    for name in req:
        role = REQUIRED_ALIASES.get(str(name).strip().lower())
        if role is None:
            # keyword match on heading text
            if not any(str(name).lower() in sec["heading"].lower() for sec in sections):
                missing_reqs.append(str(name))
            continue
        if role == "references":
            # assembly generates the reference list from the registry
            if "references" not in role_to_sections and not refs_data.get("references"):
                missing_reqs.append(str(name))
            continue
        if role not in role_to_sections:
            missing_reqs.append(str(name))
    if missing_reqs:
        checks.fail("V04_required_sections", "all required sections present", "missing: " + ", ".join(missing_reqs))
    else:
        checks.ok("V04_required_sections", "all required sections present",
                  ", ".join(f"{r}:{len(role_to_sections.get(r, []))}" for r in sorted(set(role_to_sections))))

    # section order (core roles)
    order = []
    for sec in sections:
        for r in sec["roles"]:
            if r in CORE_ORDER and r not in order:
                order.append(r)
    order_issues = []

    def pos(r):
        return order.index(r) if r in order else None

    for a, b, desc in [("results", "methods", "Results appear before Methods"),
                       ("discussion", "results", "Discussion appears before Results"),
                       ("conclusion", "results", "Conclusion appears before Results"),
                       ("conclusion", "discussion", "Conclusion appears before Discussion")]:
        pa, pb = pos(a), pos(b)
        if pa is not None and pb is not None and pa < pb:
            order_issues.append(desc)
    pi_, pm_ = pos("introduction"), pos("methods")
    if pi_ is not None and pm_ is not None and pi_ > pm_:
        order_issues.append("Introduction appears after Methods")
    if order_issues:
        checks.fail("V05_section_order", "core sections follow a logical narrative order", "; ".join(order_issues))
    else:
        checks.ok("V05_section_order", "core sections follow a logical narrative order", " > ".join(order))

    # evidence sets
    para_ids = {p["id"] for p in mats.get("paragraphs", [])}
    table_ids = {t["id"] for t in mats.get("tables", [])}
    fact_ids = {f["id"] for f in facts_data.get("facts", [])}
    ref_ids = set(refs_data.get("by_id", {}).keys()) | set(refs_data.get("by_key", {}).keys())
    fig_ids = {f["id"] for f in mats.get("figures", [])}
    source_ids = {s["id"] for s in mats.get("sources", [])}
    caption_labels = {c["label"].lower() for c in mats.get("captions", [])}
    corpus = read_text(work / "corpus.txt") if (work / "corpus.txt").exists() else ""
    corpus_sq = squash(corpus)
    evidence_ok = para_ids | table_ids | fact_ids | ref_ids | fig_ids | source_ids

    def resolve_evidence(ref):
        if isinstance(ref, dict):
            rid = str(ref.get("ref") or ref.get("id") or "")
            q = ref.get("quote")
            if q is not None and (len(str(q)) < 8 or squash(str(q)) not in corpus_sq):
                return False, f"quote not found in materials: {str(q)[:50]!r}"
            ref = rid
        r = str(ref).strip()
        if not r:
            return False, "empty evidence ref"
        if r in evidence_ok:
            return True, r
        m = re.match(r"^(?:fig(?:ure)?|table|tab)\.?\s*\d+[a-z]?$", r, re.I)
        if m and squash(r) in {squash(x) for x in caption_labels}:
            return True, r
        if len(r) >= 12 and squash(r) in corpus_sq:
            return True, "quote"
        return False, f"unknown evidence ref {r!r}"

    # paragraph evidence + claims
    body_roles = {"abstract", "introduction", "related_work", "methods", "results", "discussion",
                  "conclusion", "limitations", "other", "keywords"}
    ev_issues, claim_issues, missing_ev = [], [], []
    gaps = [g for g in (draft.get("gaps") or []) if isinstance(g, dict)]
    gap_items = " ".join(str(g.get("item", "")) + " " + str(g.get("reason", "")) for g in gaps).lower()
    for sec in sections:
        sec_roles = sec["roles"]
        is_decl = any(r in DECL_ROLES for r in sec_roles)
        is_refs = "references" in sec_roles
        if is_refs:
            continue
        for pi, p in enumerate(sec["paragraphs"], start=1):
            if not isinstance(p, dict):
                continue
            txt = str(p.get("text") or "")
            pid = f"§{sec['heading']} ¶{pi}"
            ev = p.get("evidence")
            if not isinstance(ev, list):
                ev = [] if ev is None else [ev]
            if not ev:
                if is_decl or sec_roles == ["keywords"]:
                    # declarations/limitations-like gaps may legitimately say 'not reported'
                    if GAP_RE.search(txt) or (sec_roles == ["keywords"]):
                        continue
                    if is_decl:
                        ev_issues.append(f"{pid}: declaration has no evidence and is not marked as a gap")
                    else:
                        ev_issues.append(f"{pid}: missing evidence")
                else:
                    missing_ev.append(pid)
            for e in ev:
                ok, why = resolve_evidence(e)
                if not ok:
                    ev_issues.append(f"{pid}: {why}")
            for c in (p.get("claims") or []):
                if not isinstance(c, dict):
                    claim_issues.append(f"{pid}: claim is not an object")
                    continue
                ct = str(c.get("text") or "")
                if len(ct) < 6 or squash(ct) not in squash(txt):
                    claim_issues.append(f"{pid}: claim text is not a verbatim substring of its paragraph: {ct[:50]!r}")
                cev = c.get("evidence") or []
                if not cev:
                    claim_issues.append(f"{pid}: claim has no evidence: {ct[:40]!r}")
                for e in cev:
                    ok, why = resolve_evidence(e)
                    if not ok:
                        claim_issues.append(f"{pid}: claim evidence {why}")
                for ck in (c.get("citations") or []):
                    if str(ck) not in ref_ids:
                        claim_issues.append(f"{pid}: claim cites unknown reference {ck!r}")
    if missing_ev:
        checks.fail("V06_paragraph_evidence", "every body paragraph maps to at least one material locator",
                    "missing: " + ", ".join(missing_ev[:10]))
    else:
        checks.ok("V06_paragraph_evidence", "every body paragraph maps to at least one material locator")
    if ev_issues:
        checks.fail("V07_evidence_ids", "every evidence ref resolves to a material paragraph/table/fact/reference/quote",
                    "; ".join(ev_issues[:10]))
    else:
        checks.ok("V07_evidence_ids", "every evidence ref resolves to a material paragraph/table/fact/reference/quote")
    if claim_issues:
        checks.fail("V08_claims", "claims are verbatim, carry resolvable evidence and existing citations",
                    "; ".join(claim_issues[:10]))
    else:
        checks.ok("V08_claims", "claims are verbatim, carry resolvable evidence and existing citations")

    # citations
    cite_issues, cited_keys = [], []
    for sec in sections:
        if "references" in sec["roles"]:
            continue
        for pi, p in enumerate(sec["paragraphs"], start=1):
            if not isinstance(p, dict):
                continue
            txt = str(p.get("text") or "")
            for m in CITE_RE.finditer(txt):
                for raw in re.split(r"[;,]", m.group(1)):
                    k = raw.strip().lstrip("@").strip()
                    if not k:
                        continue
                    if k not in ref_ids:
                        cite_issues.append(f"§{sec['heading']} ¶{pi}: citation [@{k}] not in the provided reference registry")
                    else:
                        cited_keys.append(k)
    # paragraph-level citations list
    for sec in sections:
        for pi, p in enumerate(sec["paragraphs"], start=1):
            if not isinstance(p, dict):
                continue
            for k in (p.get("citations") or []):
                if str(k) not in ref_ids:
                    cite_issues.append(f"§{sec['heading']} ¶{pi}: citations list references unknown {k!r}")
    # DOIs written in the draft must exist in the registry or materials
    ref_dois = {str(r.get("doi")).lower() for r in refs_data.get("references", []) if r.get("doi")}
    corpus_dois = {m.lower() for m in re.findall(r"10\.\d{4,9}/[^\s,;)]+", corpus)}
    for m in re.finditer(r"10\.\d{4,9}/[^\s,;)]+", "\n".join(all_text_parts)):
        doi = m.group(0).rstrip(".").lower()
        if doi not in ref_dois and doi not in corpus_dois:
            cite_issues.append(f"DOI {doi} is not in the provided references/materials (fabricated reference?)")
    if cite_issues:
        checks.fail("V09_citations", "every citation exists in the provided reference registry; no new DOI",
                    "; ".join(cite_issues[:10]))
    else:
        checks.ok("V09_citations", "every citation exists in the provided reference registry; no new DOI",
                  f"{len(set(cited_keys))} citation key(s) used")
    if not refs_data.get("references"):
        if any(CITE_RE.search(t) for t in all_text_parts):
            checks.fail("V10_reference_registry", "reference registry exists for the cited literature",
                        "citations are used but no references were extracted from the materials")
        else:
            checks.warn("V10_reference_registry", "reference registry exists for the cited literature",
                        "no reference entries in materials; cite nothing or provide references")
    else:
        checks.ok("V10_reference_registry", "reference registry exists for the cited literature",
                  f"{len(refs_data.get('references', []))} entries")

    # numbers traced
    corpus_numbers = set()
    for tok in extract_numbers(corpus):
        corpus_numbers |= number_forms(tok["raw"])
    for f in facts_data.get("facts", []):
        corpus_numbers |= number_forms(f.get("raw", ""))
    for r in refs_data.get("references", []):
        for tok in extract_numbers(str(r.get("raw") or "") + " " + str(r.get("year") or "")):
            corpus_numbers |= number_forms(tok["raw"])
    allow_numbers = set()
    meta = draft.get("meta") if isinstance(draft.get("meta"), dict) else {}
    for x in (meta.get("allow_numbers") or []):
        allow_numbers.add(norm_number(str(x.get("value") if isinstance(x, dict) else x)))
    labels_all = {nlabel(f.get("label") or "") for f in (draft.get("figures") or []) + (draft.get("tables") or [])}
    labels_all |= {nlabel(x) for x in caption_labels}
    unknown, allowed_hits = [], []
    for sec in sections:
        if "references" in sec["roles"]:
            continue
        for pi, p in enumerate(sec["paragraphs"], start=1):
            if not isinstance(p, dict):
                continue
            t = strip_structural(str(p.get("text") or ""))
            for tok in extract_numbers(t):
                forms = number_forms(tok["raw"])
                if forms & corpus_numbers:
                    continue
                if tok["norm"] in allow_numbers:
                    allowed_hits.append(f"§{sec['heading']} ¶{pi}: {tok['raw']} (allow_numbers)")
                    continue
                ctxs = tok["context"]
                if re.search(r"(?:^|[^A-Za-z])(?:Fig(?:ure)?s?\.?|Tables?|Tab\.?)\s*$", ctxs, re.I):
                    if re.search(r"fig", ctxs, re.I) and nlabel("fig " + tok["norm"]) in labels_all or \
                       re.search(r"tab", ctxs, re.I) and nlabel("table " + tok["norm"]) in labels_all:
                        continue
                    unknown.append(f"§{sec['heading']} ¶{pi}: {tok['raw']} refers to a figure/table that does not exist")
                    continue
                if re.search(r"(?:^|[^A-Za-z])(?:Section|Sec\.|§|Step|Ref\.?|\[|pp?\.|page|minutes?|min\b)\s*$", ctxs, re.I):
                    continue
                unknown.append(f"§{sec['heading']} ¶{pi}: {tok['raw']} not found in materials (context: {tok['context'][-50:]!r})")
    # figure captions / table rows numbers
    for f in draft.get("figures") or []:
        for tok in extract_numbers(str(f.get("caption") or "")):
            if not (number_forms(tok["raw"]) & corpus_numbers) and tok["norm"] not in allow_numbers:
                if not re.search(r"(?:^|[^A-Za-z])(?:Fig(?:ure)?s?\.?|Table)\s*$", tok["context"], re.I):
                    unknown.append(f"figure caption {f.get('label')}: {tok['raw']} not in materials")
    if unknown:
        checks.fail("V11_numbers", "every number in the manuscript traces to a material fact", "; ".join(unknown[:12]))
    else:
        checks.ok("V11_numbers", "every number in the manuscript traces to a material fact",
                  (", ".join(allowed_hits[:4]) if allowed_hits else ""))
    if allowed_hits:
        checks.warn("V11b_allow_numbers", "draft.meta.allow_numbers used for numbers without a material match",
                    "; ".join(allowed_hits[:8]))

    # figures / tables
    figs = [f for f in (draft.get("figures") or []) if isinstance(f, dict)]
    tabs = [t for t in (draft.get("tables") or []) if isinstance(t, dict)]
    fig_issues = []
    fig_labels = set()
    for f in figs:
        label = str(f.get("label") or "")
        m = re.match(r"^(?:Fig(?:ure)?\.?|图)\s*(\d+[A-Za-z]?)$", label.strip(), re.I)
        if not m:
            fig_issues.append(f"figure label {label!r} must look like 'Fig. 1'")
            continue
        fig_labels.add(nlabel("fig " + m.group(1)))
        if len(str(f.get("caption") or "")) < 10:
            fig_issues.append(f"figure {label}: caption missing/too short")
        src = f.get("source") or (f.get("sources") or [])
        src = src if isinstance(src, list) else [src]
        if not src:
            fig_issues.append(f"figure {label}: source evidence missing")
        for s in src:
            ok, why = resolve_evidence(s)
            if not ok:
                fig_issues.append(f"figure {label}: source {why}")
        img = f.get("image")
        if img and not Path(str(img)).exists():
            fig_issues.append(f"figure {label}: image path does not exist: {img}")
    tab_labels = set()
    for t in tabs:
        label = str(t.get("label") or "")
        m = re.match(r"^(?:Table|Tab\.?|表)\s*(\d+[A-Za-z]?)$", label.strip(), re.I)
        if not m:
            fig_issues.append(f"table label {label!r} must look like 'Table 1'")
            continue
        tab_labels.add(nlabel("table " + m.group(1)))
        if len(str(t.get("caption") or "")) < 10:
            fig_issues.append(f"table {label}: caption missing/too short")
        src = t.get("source") or (t.get("sources") or [])
        src = src if isinstance(src, list) else [src]
        if not src:
            fig_issues.append(f"table {label}: source evidence missing")
        for s in src:
            ok, why = resolve_evidence(s)
            if not ok:
                fig_issues.append(f"table {label}: source {why}")
        if t.get("from_table") and str(t["from_table"]) not in table_ids:
            fig_issues.append(f"table {label}: from_table {t['from_table']!r} not found in materials")
        if t.get("rows"):
            for row in t["rows"]:
                for cell in (row if isinstance(row, list) else [row]):
                    for tok in extract_numbers(str(cell)):
                        if not (number_forms(tok["raw"]) & corpus_numbers) and tok["norm"] not in allow_numbers:
                            fig_issues.append(f"table {label}: cell value {tok['raw']!r} not in materials")
    # text references to figures/tables
    for sec in sections:
        if "references" in sec["roles"]:
            continue
        for pi, p in enumerate(sec["paragraphs"], start=1):
            for m in FIG_REF_RE.finditer(str(p.get("text") or "")):
                kind = "fig" if m.group(0).lower().startswith("fig") else "table"
                key = nlabel(kind + " " + m.group(1))
                if kind == "fig" and key not in fig_labels:
                    fig_issues.append(f"§{sec['heading']} ¶{pi}: text mentions {m.group(0)!r} but no such figure is declared")
                if kind == "table" and key not in tab_labels:
                    fig_issues.append(f"§{sec['heading']} ¶{pi}: text mentions {m.group(0)!r} but no such table is declared")
    if fig_issues:
        checks.fail("V12_figures_tables", "figures/tables are labelled, captioned, sourced and referenced consistently",
                    "; ".join(fig_issues[:10]))
    else:
        checks.ok("V12_figures_tables", "figures/tables are labelled, captioned, sourced and referenced consistently",
                  f"{len(figs)} figure(s), {len(tabs)} table(s)")
    if not figs and not tabs:
        has_mat_fig = any("figure" in str(c.get("kind")) for c in mats.get("captions", [])) or mats.get("figures") or mats.get("tables")
        if has_mat_fig:
            checks.warn("V12b_visual_coverage", "materials with figures/tables are used in the manuscript",
                        "materials contain figures/tables but the draft declares none")

    # consistency: abstract vs results/methods, conclusion vs results
    def section_numbers(roles):
        nums = set()
        for sec in sections:
            if any(r in roles for r in sec["roles"]):
                for p in sec["paragraphs"]:
                    if isinstance(p, dict):
                        t = strip_structural(str(p.get("text") or ""))
                        for tok in extract_numbers(t):
                            nums |= number_forms(tok["raw"])
        return nums
    abs_nums = section_numbers({"abstract"})
    res_nums = section_numbers({"results", "methods"})
    concl_nums = section_numbers({"conclusion"})
    cons_issues = []
    for n in sorted(abs_nums - res_nums):
        cons_issues.append(f"abstract number {n!r} does not appear in Methods/Results")
    for n in sorted(concl_nums - (res_nums | abs_nums)):
        cons_issues.append(f"conclusion number {n!r} does not appear in Results/Abstract")
    if cons_issues:
        checks.fail("V13_consistency", "abstract/conclusion numbers agree with Methods/Results", "; ".join(cons_issues[:10]))
    else:
        checks.ok("V13_consistency", "abstract/conclusion numbers agree with Methods/Results",
                  f"abstract={len(abs_nums)} numbers, results/methods={len(res_nums)}")

    # word limits
    body_words = sum(sec["words"] for sec in sections
                     if not any(r in ({"references"} | DECL_ROLES) for r in sec["roles"]))
    abstract_words = sum(sec["words"] for sec in sections if "abstract" in sec["roles"])
    wl = ctx.get("word_limit")
    awl = ctx.get("abstract_word_limit")
    limit_issues, limit_warns = [], []
    if wl:
        if body_words > int(wl) * 1.05:
            limit_issues.append(f"body is {body_words} words > limit {wl}")
        elif body_words < int(wl) * 0.5:
            limit_warns.append(f"body is {body_words} words, well under the {wl}-word limit")
    if awl:
        if abstract_words > int(awl) * 1.05:
            limit_issues.append(f"abstract is {abstract_words} words > limit {awl}")
        elif abstract_words < int(awl) * 0.3:
            limit_warns.append(f"abstract is {abstract_words} words, well under the {awl}-word limit")
    if limit_issues:
        checks.fail("V14_word_limit", "manuscript and abstract respect the word limits", "; ".join(limit_issues))
    elif limit_warns:
        checks.warn("V14_word_limit", "manuscript and abstract respect the word limits", "; ".join(limit_warns))
    else:
        checks.ok("V14_word_limit", "manuscript and abstract respect the word limits",
                  f"body={body_words}" + (f"/{wl}" if wl else "") + f", abstract={abstract_words}" + (f"/{awl}" if awl else ""))

    # gaps / declarations
    gap_issues = []
    for g in gaps:
        if not str(g.get("item") or "").strip() or not str(g.get("reason") or "").strip():
            gap_issues.append("gap entry needs item and reason")
    decl_secs = [s for s in sections if any(r in DECL_ROLES for r in s["roles"])]
    for s in decl_secs:
        txt = " ".join(str(p.get("text") or "") for p in s["paragraphs"] if isinstance(p, dict))
        if GAP_RE.search(txt) and not gaps:
            gap_issues.append(f"§{s['heading']} states information is missing but draft.gaps is empty")
        if any(PLACEHOLDER_RE.search(str(p.get("text") or "")) for p in s["paragraphs"] if isinstance(p, dict)):
            gap_issues.append(f"§{s['heading']} contains placeholder text")
    if gap_issues:
        checks.fail("V15_gaps", "missing information is explicitly recorded in draft.gaps", "; ".join(gap_issues[:8]))
    else:
        checks.ok("V15_gaps", "missing information is explicitly recorded in draft.gaps", f"{len(gaps)} gap(s)")

    # language
    lang = str(ctx.get("language") or "en").lower()
    all_body_text = "\n".join(all_text_parts)
    cjk = len(re.findall(r"[\u4e00-\u9fff]", all_body_text))
    if lang in ("zh", "chinese"):
        if cjk < 50:
            checks.warn("V16_language", "output language matches the task", "zh requested but little CJK text")
        else:
            checks.ok("V16_language", "output language matches the task", f"zh ({cjk} CJK chars)")
    else:
        if cjk > max(200, len(all_body_text) * 0.3):
            checks.warn("V16_language", "output language matches the task", "en requested but much CJK text")
        else:
            checks.ok("V16_language", "output language matches the task", "en")
    if not (draft.get("sections") and any("abstract" in s["roles"] for s in sections)):
        checks.warn("V17_abstract", "abstract present", "no abstract section found")

    summary = checks.summary()
    report = {"checks": checks.items, "summary": summary, "status": summary["status"],
              "stats": {"body_words": body_words, "abstract_words": abstract_words,
                        "sections": [{"heading": s["heading"], "roles": s["roles"], "words": s["words"]}
                                     for s in sections],
                        "citations_used": sorted(set(cited_keys))}}
    write_json(work / "validation.json", report)
    print(json.dumps({
        "status": summary["status"], "counts": summary["counts"], "body_words": body_words,
        "abstract_words": abstract_words, "citations_used": sorted(set(cited_keys)),
        "failed": [c["id"] + ": " + c["detail"] for c in checks.items if c["status"] == "fail"],
        "warned": [c["id"] + ": " + c["detail"] for c in checks.items if c["status"] == "warn"],
    }, ensure_ascii=False, indent=2))
    return 0 if summary["counts"]["fail"] == 0 else 2


if __name__ == "__main__":
    raise SystemExit(main())
