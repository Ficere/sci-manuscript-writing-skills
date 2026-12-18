#!/usr/bin/env python3
"""End-to-end self-check on synthetic research materials (never hidden cases).

Creates work/_selfcheck/ with notes.md, data.csv, references.bib, figure1.png and a case.json;
runs discover -> extract_materials -> validate (draft written by this script from the materials)
-> assemble; then 11 negative tests (invented number, fabricated citation, missing section,
missing evidence, unknown evidence id, abstract inconsistency, non-verbatim claim, unknown
figure, placeholder, new DOI, fabricated table cell).

  python3 scripts/selfcheck.py --work work
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys

sys.dont_write_bytecode = True
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from common import read_json, write_json  # noqa: E402

RESULTS = []


def check(cond, name, detail=""):
    RESULTS.append({"name": name, "ok": bool(cond), "detail": str(detail)[:300]})
    print(("PASS " if cond else "FAIL ") + name + ((" :: " + str(detail)[:250]) if detail and not cond else ""))
    return bool(cond)


def run(script, *args, expect=0):
    cmd = [sys.executable, str(HERE / script)] + [str(a) for a in args]
    p = subprocess.run(cmd, capture_output=True, text=True, timeout=300,
                       env=dict(os.environ, PYTHONDONTWRITEBYTECODE="1"))
    allowed = (expect,) if isinstance(expect, int) else tuple(expect)
    if p.returncode not in allowed:
        print("CMD FAILED:", " ".join(cmd))
        print("STDOUT:", p.stdout[-2500:])
        print("STDERR:", p.stderr[-1500:])
    return p


NOTES = """# Study Notes: Sleep Duration and Recall Accuracy

## Study design
We recruited 48 healthy adults from a single university site in a randomized crossover design over 8 weeks.

Each participant completed two conditions: a full night of sleep and a night of restricted sleep.

Recall accuracy was the proportion of words correctly recalled.

We used a paired t-test to compare recall accuracy between conditions.

## Results
Recall accuracy was 0.82 after a full night of sleep and 0.71 after restricted sleep (p = 0.003).

The difference between conditions was 0.11.

Fig. 1: Recall accuracy (mean proportion correct) after a full night of sleep and after restricted sleep.

## Limitations
The sample was small and came from a single site.

Sleep was self-reported and sleep architecture was not measured.

The 8-week follow-up may not reflect long-term retention.

## Data availability
Data and analysis code are available from the corresponding author on reasonable request.

## Funding
This work was supported by internal university funds (grant no. 2024-118).

## Conflicts of interest
The authors declare no competing interests.

## Author contributions
A.S. designed the study, collected data and wrote the manuscript.

B.J. analysed the data and revised the manuscript.
"""

BIB = """@article{smith2019,
  author = {Smith, Alice and Jones, Bob},
  title = {Sleep and memory consolidation},
  journal = {Nature Neuroscience},
  year = {2019},
  doi = {10.1038/s41593-019-0001-2}
}

@article{jones2021,
  author = {Jones, Bob},
  title = {Cue reactivity in memory},
  journal = {Cell Reports},
  year = {2021},
  doi = {10.1016/j.celrep.2021.000001}
}

@article{lee2020,
  author = {Lee, Carol},
  title = {Recall accuracy measurement in sleep studies},
  journal = {Journal of Sleep Research},
  year = {2020},
  doi = {10.1111/jsr.2020.0002}
}
"""

CSV = "condition,mean,se\nsleep,0.82,0.03\nwake,0.71,0.04\n"


def find_m(work, substr):
    mats = read_json(work / "materials.json", {}) or {}
    for p in mats.get("paragraphs", []):
        if substr.lower() in p["text"].lower():
            return p["id"]
    raise SystemExit(f"selfcheck bug: material paragraph not found: {substr!r}")


def build_draft(work):
    m_design = find_m(work, "We recruited 48 healthy adults")
    m_conditions = find_m(work, "Each participant completed two conditions")
    m_measure = find_m(work, "Recall accuracy was the proportion")
    m_test = find_m(work, "We used a paired t-test")
    m_results = find_m(work, "Recall accuracy was 0.82 after")
    m_figcap = find_m(work, "Fig. 1:")
    m_limit = find_m(work, "The sample was small")
    m_limit2 = find_m(work, "Sleep was self-reported")
    m_limit3 = find_m(work, "The 8-week follow-up")
    m_data = find_m(work, "Data and analysis code")
    m_fund = find_m(work, "This work was supported")
    m_conf = find_m(work, "The authors declare")
    m_auth = find_m(work, "A.S. designed the study")
    m_diff = find_m(work, "The difference between conditions")
    refs = read_json(work / "references.json", {}) or {}
    by_key = refs.get("by_key", {})
    r1 = by_key.get("smith2019") or by_key.get("R1") or "R1"
    r2 = by_key.get("jones2021") or by_key.get("R2") or "R2"
    r3 = by_key.get("lee2020") or by_key.get("R3") or "R3"

    def P(text, evidence, claims=None, citations=None):
        rec = {"text": text, "evidence": evidence}
        if claims is not None:
            rec["claims"] = claims
        if citations:
            rec["citations"] = citations
        return rec

    sections = [
        {"heading": "Abstract", "role": "abstract", "paragraphs": [
            P("Sleep is thought to support memory consolidation. We examined whether sleep duration is associated "
              "with recall accuracy in 48 healthy adults in a randomized crossover study over 8 weeks. Recall "
              "accuracy was 0.82 after a full night of sleep and 0.71 after restricted sleep (p = 0.003) "
              f"[@{r1}]. These findings suggest that a full night of sleep is associated with higher recall "
              "accuracy in this sample.",
              [m_design, m_results, m_measure, r1],
              claims=[{"text": "Recall accuracy was 0.82 after a full night of sleep and 0.71 after restricted "
                               f"sleep (p = 0.003) [@{r1}].",
                       "evidence": [m_results, r1, "T1"], "citations": [r1],
                       "numbers": ["0.82", "0.71", "0.003"]}],
              citations=[r1])]},
        {"heading": "Introduction", "role": "introduction", "paragraphs": [
            P("Sleep is thought to support memory consolidation "
              f"[@{r1}]. Prior work has examined cue reactivity in memory [@{r2}], and recall accuracy has been "
              f"measured in sleep studies [@{r3}].",
              [m_figcap, r1, r2, r3],
              claims=[{"text": "Sleep is thought to support memory consolidation "
                               f"[@{r1}].",
                       "evidence": [r1], "citations": [r1]}],
              citations=[r1, r2, r3]),
            P("We examined whether sleep duration is associated with recall accuracy in healthy adults.",
              [m_design, m_measure])]},
        {"heading": "Methods", "role": "methods", "paragraphs": [
            P("We recruited 48 healthy adults from a single university site in a randomized crossover design "
              "over 8 weeks. Each participant completed a full night of sleep and a night of restricted sleep, "
              "and recall accuracy was the proportion of words correctly recalled.",
              [m_design, m_conditions, m_measure],
              claims=[{"text": "We recruited 48 healthy adults from a single university site in a randomized "
                               "crossover design over 8 weeks.",
                       "evidence": [m_design], "numbers": ["48", "8"]}]),
            P("We used a paired t-test to compare recall accuracy between conditions.",
              [m_test],
              claims=[{"text": "We used a paired t-test to compare recall accuracy between conditions.",
                       "evidence": [m_test]}])]},
        {"heading": "Results", "role": "results", "paragraphs": [
            P("Recall accuracy was 0.82 after a full night of sleep and 0.71 after restricted sleep "
              "(p = 0.003; Table 1). The difference between conditions was 0.11.",
              [m_results, m_diff, "T1"],
              claims=[{"text": "Recall accuracy was 0.82 after a full night of sleep and 0.71 after restricted "
                               "sleep (p = 0.003; Table 1).",
                       "evidence": [m_results, "T1"], "numbers": ["0.82", "0.71", "0.003"]},
                      {"text": "The difference between conditions was 0.11.",
                       "evidence": [m_diff], "numbers": ["0.11"]}]),
            P("Recall accuracy by condition is summarized in Fig. 1 and Table 1.",
              [m_figcap, "T1"])]},
        {"heading": "Discussion", "role": "discussion", "paragraphs": [
            P("In this sample, a full night of sleep was associated with higher recall accuracy than restricted "
              f"sleep, consistent with prior work on sleep and memory consolidation [@{r1}]. The observed "
              "difference of 0.11 is consistent with the reported group means.",
              [m_results, m_diff, r1],
              claims=[{"text": "In this sample, a full night of sleep was associated with higher recall accuracy "
                               f"than restricted sleep, consistent with prior work on sleep and memory consolidation [@{r1}].",
                       "evidence": [m_results, r1], "citations": [r1], "numbers": ["0.82", "0.71"]}],
              citations=[r1]),
            P("The sample was small and came from a single site, and sleep was self-reported; sleep architecture "
              "was not measured. The 8-week follow-up may not capture long-term retention.",
              [m_limit, m_limit2, m_limit3],
              claims=[{"text": "The sample was small and came from a single site, and sleep was self-reported; "
                               "sleep architecture was not measured.",
                       "evidence": [m_limit, m_limit2]},
                      {"text": "The 8-week follow-up may not capture long-term retention.",
                       "evidence": [m_limit3], "numbers": ["8"]}])]},
        {"heading": "Conclusion", "role": "conclusion", "paragraphs": [
            P("In this sample, a full night of sleep was associated with higher recall accuracy than restricted "
              "sleep. The findings should be generalized cautiously because of the small single-site sample and "
              "the 8-week follow-up.",
              [m_results, m_limit, m_limit3],
              claims=[{"text": "In this sample, a full night of sleep was associated with higher recall accuracy "
                               "than restricted sleep.",
                       "evidence": [m_results], "numbers": ["0.82", "0.71"]}])]},
        {"heading": "Data Availability", "role": "data_availability", "paragraphs": [
            P("Data and analysis code are available from the corresponding author on reasonable request.",
              [m_data], claims=[{"text": "Data and analysis code are available from the corresponding author on "
                                         "reasonable request.", "evidence": [m_data]}])]},
        {"heading": "Funding", "role": "funding", "paragraphs": [
            P("This work was supported by internal university funds (grant no. 2024-118).",
              [m_fund], claims=[{"text": "This work was supported by internal university funds (grant no. 2024-118).",
                                 "evidence": [m_fund], "numbers": ["2024", "118"]}])]},
        {"heading": "Conflicts of Interest", "role": "conflicts", "paragraphs": [
            P("The authors declare no competing interests.", [m_conf],
              claims=[{"text": "The authors declare no competing interests.", "evidence": [m_conf]}])]},
        {"heading": "Author Contributions", "role": "author_contributions", "paragraphs": [
            P("A.S. designed the study, collected data and wrote the manuscript. B.J. analysed the data and revised "
              "the manuscript.", [m_auth],
              claims=[{"text": "A.S. designed the study, collected data and wrote the manuscript.",
                       "evidence": [m_auth]}])]},
    ]
    figures = [{"label": "Fig. 1",
                "caption": "Recall accuracy (mean proportion correct) after a full night of sleep and after "
                           "restricted sleep.",
                "source": [m_figcap, "T1", "Fig. 1"], "from_figure": "IMG1"}]
    tables = [{"label": "Table 1", "caption": "Recall accuracy by condition.", "source": ["T1"], "from_table": "T1"}]
    gaps = [{"item": "Sample-size justification",
             "reason": "The provided materials do not report a power analysis or sample-size justification.",
             "needs_author_input": True}]
    return {
        "case_id": "SYN-WRITE-001",
        "title": "Sleep Duration and Recall Accuracy in a Randomized Crossover Study",
        "language": "en",
        "sections": sections,
        "figures": figures,
        "tables": tables,
        "gaps": gaps,
        "meta": {"citation_style": "numeric"},
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--work", default="work")
    args = ap.parse_args()
    work_root = Path(args.work).resolve()
    root = work_root / "_selfcheck"
    if root.exists():
        shutil.rmtree(root)
    inp = root / "input"
    work = root / "work"
    out = root / "output"
    (inp / "materials" / "figures").mkdir(parents=True, exist_ok=True)
    for d in (work, out):
        d.mkdir(parents=True, exist_ok=True)
    (inp / "materials" / "notes.md").write_text(NOTES, encoding="utf-8")
    (inp / "materials" / "data.csv").write_text(CSV, encoding="utf-8")
    (inp / "materials" / "references.bib").write_text(BIB, encoding="utf-8")
    try:
        from PIL import Image, ImageDraw  # type: ignore
        img = Image.new("RGB", (720, 420), "white")
        d = ImageDraw.Draw(img)
        d.rectangle([80, 60, 340, 300], outline="black", fill="#4C78A8")
        d.rectangle([400, 130, 660, 300], outline="black", fill="#F58518")
        d.text((150, 320), "sleep", fill="black")
        d.text((490, 320), "wake", fill="black")
        d.text((60, 20), "Recall accuracy (synthetic)", fill="black")
        img.save(inp / "materials" / "figures" / "figure1.png")
    except Exception:
        pass
    write_json(inp / "case.json", {
        "case_id": "SYN-WRITE-001",
        "language": "en",
        "genre": "original_article",
        "citation_style": "numeric",
        "word_limit": 600,
        "abstract_word_limit": 200,
        "required_sections": ["Abstract", "Introduction", "Methods", "Results", "Discussion", "Conclusion",
                              "Data Availability", "Funding", "Conflicts of Interest", "Author Contributions",
                              "References"],
        "task_instruction": "Write a complete original research article from the provided materials for a sleep "
                            "journal, with numeric citations and all required sections.",
        "output_contract": ["case_id", "status", "deliverable", "preserved_facts", "evidence_map",
                            "change_log", "version_boundary", "references", "gaps", "sections"],
    })
    (inp / "task.md").write_text("Synthetic writing case (not a hidden case).\n", encoding="utf-8")

    run("probe_env.py", "--work", work)
    run("discover.py", "--input", inp, "--work", work)
    run("extract_materials.py", "--input", inp, "--work", work)
    ctx = read_json(work / "case_context.json", {})
    mats = read_json(work / "materials.json", {})
    refs = read_json(work / "references.json", {})
    check(ctx.get("case_id") == "SYN-WRITE-001", "discover: case_id", ctx.get("case_id"))
    check(ctx.get("citation_style") == "numeric", "discover: citation style", ctx.get("citation_style"))
    check(len(mats.get("paragraphs", [])) >= 15, "extract: material paragraphs", len(mats.get("paragraphs", [])))
    check(len(refs.get("references", [])) == 3, "extract: 3 bib references", len(refs.get("references", [])))
    check(any(t["name"] == "data" for t in mats.get("tables", [])), "extract: data.csv table", [t["id"] for t in mats.get("tables", [])])
    check(any(f.get("label") == "Fig. 1" for f in mats.get("figures", [])), "extract: figure1 mapped to Fig. 1",
          [(f["id"], f.get("label")) for f in mats.get("figures", [])])
    check(any(c["label"] == "Fig. 1" for c in mats.get("captions", [])), "extract: Fig. 1 caption")

    draft = build_draft(work)
    write_json(work / "draft.json", draft)
    r = run("validate.py", "--work", work, expect=(0, 2))
    v = read_json(work / "validation.json", {})
    check(r.returncode == 0, "validate: positive draft passes",
          f"fails={[c['id'] + ':' + c['detail'][:120] for c in v.get('checks', []) if c['status'] == 'fail']}")
    check(v.get("summary", {}).get("counts", {}).get("fail", 0) == 0, "validate: zero failures")
    check(v.get("stats", {}).get("body_words", 0) > 200, "validate: body word count", v.get("stats", {}).get("body_words"))
    check(set(v.get("stats", {}).get("citations_used", [])) >= set(["R1"]), "validate: citations used",
          v.get("stats", {}).get("citations_used"))

    r = run("assemble.py", "--work", work, "--out", out, expect=(0, 2))
    result = read_json(out / "result.json", {})
    for k in ["case_id", "status", "deliverable", "preserved_facts", "evidence_map", "change_log",
              "version_boundary", "references", "gaps", "sections"]:
        check(k in result, f"assemble: result has contract field {k}")
    check(result.get("case_id") == "SYN-WRITE-001", "assemble: case_id preserved", result.get("case_id"))
    check(result.get("status") in ("ok", "partial"), "assemble: status honest", result.get("status"))
    md_path = out / "manuscript.md"
    check(md_path.exists() and md_path.stat().st_size > 1500, "assemble: manuscript.md written")
    md = md_path.read_text(encoding="utf-8") if md_path.exists() else ""
    for h in ["Abstract", "Introduction", "Methods", "Results", "Discussion", "Conclusion", "Data Availability",
              "Funding", "Conflicts of Interest", "Author Contributions", "References"]:
        check(f"## {h}" in md, f"assemble: section {h} rendered in manuscript")
    check("[1]" in md and "[2]" in md and "[3]" in md, "assemble: numeric citations rendered")
    check("Sleep and memory consolidation" in md and "doi:10.1038/s41593-019-0001-2" in md,
          "assemble: reference list rendered with DOI")
    check("figures/Fig_1.png" in md and (out / "figures" / "Fig_1.png").exists(),
          "assemble: real figure image copied and embedded")
    check("| condition | mean | se |" in md and "| sleep | 0.82 | 0.03 |" in md, "assemble: table rendered")
    check("Gaps and items requiring author confirmation" in md and "Sample-size justification" in md,
          "assemble: gaps section rendered")
    em = read_json(out / "evidence_map.json", {})
    check(em.get("citations") and len(em["citations"]) == 3, "assemble: citation map has 3 references")
    check(result.get("preserved_facts", {}).get("numbers_used_count", 0) >= 5, "assemble: preserved numbers recorded",
          result.get("preserved_facts", {}).get("numbers_used_count"))
    check((out / "manuscript.docx").exists() or read_json(out / "exceptions.json", {}).get("exceptions"),
          "assemble: docx rendered or exception recorded")
    check((out / "draft.json").exists() and (out / "manuscript.json").exists(), "assemble: structured copies written")

    # ================= negative tests
    base_work = work

    def neg(name, mutate, expect_ids):
        nroot = root / f"neg_{name}"
        if nroot.exists():
            shutil.rmtree(nroot)
        nwork = nroot / "work"
        shutil.copytree(base_work, nwork)
        d = read_json(nwork / "draft.json")
        mutate(d)
        write_json(nwork / "draft.json", d)
        rr = run("validate.py", "--work", nwork, expect=2)
        vv = read_json(nwork / "validation.json", {})
        fails = [c["id"] for c in vv.get("checks", []) if c["status"] == "fail"]
        check(rr.returncode == 2 and any(f in fails for f in expect_ids),
              f"neg: {name} rejected", f"rc={rr.returncode} fails={fails}")

    def mut_number(d):
        d["sections"][3]["paragraphs"][0]["text"] += " Recall reached 0.99 in one condition."

    def mut_citation(d):
        d["sections"][3]["paragraphs"][1]["text"] += " See also [@R99]."

    def mut_missing_section(d):
        d["sections"] = [s for s in d["sections"] if s["heading"] != "Discussion"]

    def mut_missing_evidence(d):
        d["sections"][3]["paragraphs"][1]["evidence"] = []

    def mut_unknown_evidence(d):
        d["sections"][3]["paragraphs"][1]["evidence"] = ["M999"]

    def mut_abstract_number(d):
        d["sections"][0]["paragraphs"][0]["text"] = "In 2024, " + d["sections"][0]["paragraphs"][0]["text"]

    def mut_claim(d):
        d["sections"][3]["paragraphs"][0]["claims"][0]["text"] = "Recall accuracy was much higher after sleep."

    def mut_figure_ref(d):
        d["sections"][3]["paragraphs"][1]["text"] += " Details are in Fig. 3."

    def mut_placeholder(d):
        d["sections"][0]["paragraphs"][0]["text"] += " TODO: add citation."

    def mut_doi(d):
        d["sections"][2]["paragraphs"][0]["text"] += " See doi:10.9999/fake.2024.1."

    def mut_table(d):
        d["tables"][0]["rows"] = [["sleep", "0.99", "0.03"], ["wake", "0.71", "0.04"]]

    def mut_claim_evidence(d):
        d["sections"][3]["paragraphs"][0]["claims"][0]["evidence"] = []

    neg("invented_number", mut_number, ["V11_numbers"])
    neg("fabricated_citation", mut_citation, ["V09_citations"])
    neg("missing_section", mut_missing_section, ["V04_required_sections"])
    neg("missing_evidence", mut_missing_evidence, ["V06_paragraph_evidence"])
    neg("unknown_evidence", mut_unknown_evidence, ["V07_evidence_ids"])
    neg("abstract_inconsistent", mut_abstract_number, ["V13_consistency"])
    neg("nonverbatim_claim", mut_claim, ["V08_claims"])
    neg("unknown_figure", mut_figure_ref, ["V12_figures_tables"])
    neg("placeholder", mut_placeholder, ["V03_title_placeholders"])
    neg("new_doi", mut_doi, ["V09_citations"])
    neg("fabricated_table_cell", mut_table, ["V12_figures_tables"])
    neg("claim_without_evidence", mut_claim_evidence, ["V08_claims"])

    passed = sum(1 for x in RESULTS if x["ok"])
    total = len(RESULTS)
    write_json(root / "selfcheck_report.json", {"passed": passed, "total": total, "checks": RESULTS})
    print(f"\nRESULT: {'PASS' if passed == total else 'FAIL'} ({passed}/{total} checks)")
    if passed != total:
        print("Failed:", [x["name"] for x in RESULTS if not x["ok"]])
    return 0 if passed == total else 2


if __name__ == "__main__":
    raise SystemExit(main())
