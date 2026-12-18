#!/usr/bin/env python3
"""selfcheck.py — end-to-end synthetic test for the manuscript-revision skill.

Runs probe -> read_case -> index -> parse_comments -> apply_edits ->
build_deliverables on self-made synthetic materials (not an official case),
then exercises validation negatives, preserved-fact checks and the multi-round
ledger.  Exits non-zero on failure.

Usage:
  python3 selfcheck.py --work /app/work/_selfcheck
"""
from __future__ import annotations

import argparse
import copy
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
SCRIPTS = HERE if (HERE / "apply_edits.py").exists() else HERE / "scripts"

MANUSCRIPT = """# Interleukin-6 blockade restores CD8+ T-cell function in solid tumors

## Abstract

IL-6 signaling promotes CD8+ T-cell exhaustion in solid tumors. Here we show that anti-IL-6 treatment increased IFN-γ+ CD8+ T cells in patients with solid tumors. In a cohort of 42 patients, anti-IL-6 treatment increased IFN-γ+ CD8+ T cells from 12.5% to 24.0% (p = 0.03). We conclude that IL-6 blockade reverses T-cell exhaustion.

## Introduction

IL-6 is a key driver of T-cell exhaustion in chronic inflammation and cancer [1,2]. Checkpoint blockade reinvigorates exhausted CD8+ T cells in a subset of patients, but resistance mechanisms remain incompletely understood. Here we asked whether IL-6 blockade improves CD8+ T-cell function in patients with advanced solid tumors.

## Methods

### Participants

We enrolled 42 patients with advanced solid tumors between January 2019 and December 2020 (single-arm, open-label design). All patients received anti-IL-6 antibody every two weeks for 12 weeks.

### Flow cytometry

Peripheral blood mononuclear cells were collected at baseline and week 12. Cells were stained with antibodies against CD8, IFN-γ and PD-1 and analyzed on a flow cytometer.

### Statistical analysis

Two-sided t tests were used; p < 0.05 was considered significant.

### Animals

Mice were housed under specific-pathogen-free conditions and received anti-IL-6 antibody or isotype control.

## Results

In a cohort of 42 patients, anti-IL-6 treatment increased IFN-γ+ CD8+ T cells from 12.5% to 24.0% (p = 0.03; n = 21 per group). Tumor-infiltrating CD8+ T cells showed reduced PD-1 expression after treatment (mean fluorescence intensity 1,240 vs 1,810; p = 0.04). These results demonstrate that IL-6 blockade reverses exhaustion.

## Discussion

Our findings demonstrate that IL-6 blockade reverses T-cell exhaustion and suggest this therapy could cure solid tumors.

## Data availability

Data are available on reasonable request.

## References

[1] Synthetic example reference on IL-6 and T-cell exhaustion. Journal of Synthetic Immunology (2018).

[2] Synthetic example reference on checkpoint blockade resistance. Journal of Synthetic Oncology (2019).
"""

COMMENTS = """# Reviewer comments (synthetic summary)

## Reviewer 1

1. The claim that IL-6 blockade "reverses T-cell exhaustion" is overstated. Please temper the causal language in the Abstract, Results and Discussion, and (a) distinguish correlation from causation and (b) add a limitation about the small cohort.
2. The statistical analysis is not sufficiently described. (1) Report the exact test used for each comparison and (2) describe the multiple-comparison correction; if none was applied, state this explicitly. (3) Please provide the raw data and analysis code in a public repository.
3. The ethics statement is missing: please add the institutional review board approval number and informed-consent statement, and confirm that animal experiments were approved.

## Reviewer 2

4. Please cite prior work on IL-6 and checkpoint blockade, for example the 2020 Clinical Cancer Research study, and discuss how the current findings extend it.
5. Minor: the Abstract would benefit from a clear statement of the study design.
"""

CASE = {
    "case_id": "SELFCHECK-REVISION-01",
    "task_instruction": "Synthetic self-check revision exercise.",
    "output_contract": {
        "case_id": "keep",
        "deliverable": "editable revised manuscript",
        "preserved_facts": "numbers, conditions, terms and sources must not change without justification",
        "evidence_map": "key claims mapped to source locations",
        "change_log": "edit actions, reasons and open issues",
    },
}

EDITS = [
    {"id": "E01", "op": "replace", "find": "We conclude that IL-6 blockade reverses T-cell exhaustion.",
     "replace": "We conclude that IL-6 blockade is associated with improved CD8+ T-cell function; the small sample size limits causal inference.",
     "comment_ids": ["C1"], "sub_requirement_ids": ["C1.1", "C1.2"], "reason": "Temper Abstract conclusion and state small-cohort limitation.", "evidence_ids": ["EV4"]},
    {"id": "E02", "op": "replace", "find": "These results demonstrate that IL-6 blockade reverses exhaustion.",
     "replace": "These results show that IL-6 blockade is associated with reduced markers of exhaustion; causality cannot be established from this single-arm cohort.",
     "comment_ids": ["C1"], "sub_requirement_ids": ["C1.1"], "reason": "Replace causal wording in Results.", "evidence_ids": ["EV4"]},
    {"id": "E03", "op": "replace",
     "find": "Our findings demonstrate that IL-6 blockade reverses T-cell exhaustion and suggest this therapy could cure solid tumors.",
     "replace": "Our findings suggest that IL-6 blockade may improve CD8+ T-cell function. Because the cohort was small (n = 42) and single-arm, causality and generalizability remain uncertain.",
     "comment_ids": ["C1"], "sub_requirement_ids": ["C1.1", "C1.2"], "reason": "Temper Discussion and add limitation.", "evidence_ids": ["EV4"]},
    {"id": "E04", "op": "replace", "find": "Two-sided t tests were used; p < 0.05 was considered significant.",
     "replace": "Two-sided Welch t tests were used for all between-group comparisons; p < 0.05 was considered significant. No multiple-comparison correction was applied; effect sizes with 95% confidence intervals are reported for every comparison.",
     "comment_ids": ["C2"], "sub_requirement_ids": ["C2.1", "C2.2", "C2.3", "C2.4"], "reason": "Specify test, state no correction, add effect sizes with 95% CIs.", "evidence_ids": []},
    {"id": "E05", "op": "replace", "find": "Data are available on reasonable request.",
     "replace": "Data and analysis code will be deposited in a public repository; the repository identifier will be added by the authors before submission.",
     "comment_ids": ["C2"], "sub_requirement_ids": ["C2.5"], "reason": "Public-deposit commitment; repository ID still pending author action.", "evidence_ids": ["EV1"]},
    {"id": "E06", "op": "insert_after_section", "section": "methods", "heading": "Ethics statement",
     "replace": "The study protocol was approved by the institutional review board (approval number to be confirmed by the authors). All participants provided written informed consent. Animal experiments were approved by the institutional animal care and use committee (approval number to be confirmed by the authors).",
     "comment_ids": ["C3"], "sub_requirement_ids": ["C3.1"], "reason": "Add missing ethics statement; approval numbers are placeholders.", "evidence_ids": ["EV2"]},
    {"id": "E07", "op": "insert_after_paragraph", "target": "P002",
     "replace": "Prior work on IL-6 signaling and checkpoint blockade resistance has been reported [3]; here we extend those observations by measuring CD8+ T-cell function during IL-6 blockade in patients.",
     "comment_ids": ["C4"], "sub_requirement_ids": ["C4.1"], "reason": "Cite prior work and state how the study extends it.", "evidence_ids": ["EV3"]},
    {"id": "E08", "op": "insert_after_section", "section": "references",
     "replace": "[3] Clinical Cancer Research (2020) study on IL-6 signaling and checkpoint blockade (full citation details to be confirmed by the authors).",
     "comment_ids": ["C4"], "sub_requirement_ids": ["C4.1"], "reason": "Add reference [3]; details need author completion.", "evidence_ids": ["EV3"]},
    {"id": "E09", "op": "replace",
     "find": "Here we show that anti-IL-6 treatment increased IFN-γ+ CD8+ T cells in patients with solid tumors.",
     "replace": "In this single-arm, open-label study, we show that anti-IL-6 treatment increased IFN-γ+ CD8+ T cells in patients with solid tumors.",
     "comment_ids": ["C5"], "sub_requirement_ids": ["C5.1"], "reason": "State the study design in the Abstract.", "evidence_ids": []},
]

RESPONSES = [
    {"comment_id": "C1", "sub_requirement_ids": ["C1.1", "C1.2", "C1.3"], "decision": "accepted", "tone": "accept",
     "response_text": "We thank the reviewer. We tempered the causal language in the Abstract, Results and Discussion and added the small-cohort limitation (E01–E03).",
     "edit_ids": ["E01", "E02", "E03"], "evidence_ids": ["EV4"]},
    {"comment_id": "C2", "sub_requirement_ids": ["C2.1", "C2.2", "C2.3", "C2.4"], "decision": "accepted", "tone": "accept",
     "response_text": "The Statistical analysis section now names the tests, states explicitly that no multiple-comparison correction was applied, and reports effect sizes with 95% confidence intervals (E04).",
     "edit_ids": ["E04"], "evidence_ids": []},
    {"comment_id": "C2", "sub_requirement_ids": ["C2.5"], "decision": "partially_accepted", "tone": "accept",
     "response_text": "We replaced the on-request statement with a public-repository commitment (E05). No repository identifier exists in the supplied materials, so the deposit is pending author action.",
     "edit_ids": ["E05"], "evidence_ids": ["EV1"],
     "limitations": "Repository deposit and DOI pending author action."},
    {"comment_id": "C3", "sub_requirement_ids": ["C3.1"], "decision": "partially_accepted", "tone": "accept",
     "response_text": "We added an Ethics statement covering IRB approval, written informed consent and animal-ethics approval (E06). Approval numbers are not in the supplied baseline and are flagged as placeholders.",
     "edit_ids": ["E06"], "evidence_ids": ["EV2"],
     "limitations": "IRB and animal-committee approval numbers remain to be confirmed by the authors."},
    {"comment_id": "C4", "sub_requirement_ids": ["C4.1"], "decision": "accepted", "tone": "accept",
     "response_text": "We now cite prior work on IL-6 and checkpoint blockade in the Introduction and explain how our study extends it (E07), with reference [3] added (E08).",
     "edit_ids": ["E07", "E08"], "evidence_ids": ["EV3"],
     "limitations": "Full bibliographic details were not supplied; reference [3] is a placeholder."},
    {"comment_id": "C5", "sub_requirement_ids": ["C5.1"], "decision": "accepted", "tone": "accept",
     "response_text": "We revised the opening of the Abstract to state that the study was single-arm and open-label (E09).",
     "edit_ids": ["E09"], "evidence_ids": []},
]

EVIDENCE = {"items": [
    {"id": "EV1", "comment_id": "C2", "sub_requirement_ids": ["C2.5"], "type": "data", "status": "planned",
     "description": "Public repository for raw data and analysis code",
     "source": {"file": "materials/reviewer-comments.md", "quote": "Please provide the raw data and analysis code in a public repository."},
     "cannot_do_reason": "No repository identifier is present in the supplied materials; authors must deposit data and add the DOI.",
     "alternative": "Commitment statement added (E05)."},
    {"id": "EV2", "comment_id": "C3", "sub_requirement_ids": ["C3.1"], "type": "other", "status": "partial",
     "description": "IRB approval number, informed consent, animal-ethics approval",
     "cannot_do_reason": "Approval numbers are not in the supplied baseline; placeholders inserted."},
    {"id": "EV3", "comment_id": "C4", "sub_requirement_ids": ["C4.1"], "type": "citation", "status": "partial",
     "description": "Citation of the 2020 Clinical Cancer Research study",
     "cannot_do_reason": "Full bibliographic details were not supplied; reference [3] is a placeholder."},
    {"id": "EV4", "comment_id": "C1", "sub_requirement_ids": ["C1.1", "C1.2", "C1.3"], "type": "text", "status": "provided",
     "description": "Causal claims tempered and small-cohort limitation added"},
]}


class Checker:
    def __init__(self):
        self.passed = 0
        self.failed = 0
        self.lines = []

    def check(self, name, cond, detail=""):
        ok = bool(cond)
        self.passed += 1 if ok else 0
        self.failed += 0 if ok else 1
        mark = "ok  " if ok else "FAIL"
        self.lines.append(f"[{mark}] {name}" + (f" — {detail}" if detail else ""))
        print(self.lines[-1], flush=True)
        return ok


def run(script, args, env):
    p = subprocess.run([sys.executable, str(SCRIPTS / script)] + args, capture_output=True, text=True, env=env)
    return p.returncode, p.stdout, p.stderr


def write_json(path, obj):
    Path(path).write_text(json.dumps(obj, ensure_ascii=False, indent=2), encoding="utf-8")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--work", default=None)
    args = ap.parse_args()
    if args.work:
        work = Path(args.work)
    elif Path("/app").exists() and os.access("/app", os.W_OK):
        work = Path("/app/work/_selfcheck")
    else:
        work = Path.cwd() / "work" / "selfcheck"
    if work.exists():
        shutil.rmtree(work)
    inp = work / "input"
    (inp / "materials").mkdir(parents=True, exist_ok=True)
    (inp / "materials" / "manuscript-baseline.md").write_text(MANUSCRIPT, encoding="utf-8")
    (inp / "materials" / "reviewer-comments.md").write_text(COMMENTS, encoding="utf-8")
    write_json(inp / "case.json", CASE)
    (inp / "task.md").write_text("# Synthetic self-check\nRevise the baseline and respond point by point.\n", encoding="utf-8")
    w = work / "w"
    w.mkdir(parents=True, exist_ok=True)
    out = work / "out"
    out.mkdir(exist_ok=True)
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1")
    C = Checker()

    rc, so, se = run("probe_env.py", ["--work", str(w)], env)
    C.check("probe_env", rc == 0 and (w / "env_report.json").exists(), f"rc={rc}")

    rc, so, se = run("read_case.py", ["--input", str(inp), "--work", str(w)], env)
    inv = json.loads((w / "case_inventory.json").read_text()) if (w / "case_inventory.json").exists() else {}
    C.check("read_case detects manuscript + comments + contract",
            rc == 0 and inv.get("manuscript_path") == "materials/manuscript-baseline.md"
            and inv.get("comments_paths") == ["materials/reviewer-comments.md"]
            and set(CASE["output_contract"]) <= set(inv.get("output_contract_keys", [])),
            f"rc={rc} ms={inv.get('manuscript_path')} cm={inv.get('comments_paths')}")

    rc, so, se = run("index_manuscript.py", ["--input", str(inp), "--work", str(w)], env)
    idx = json.loads((w / "baseline_index.json").read_text()) if (w / "baseline_index.json").exists() else {}
    secs = {s["section"] for s in idx.get("sections", [])}
    C.check("index_manuscript structure",
            rc == 0 and len(idx.get("paragraph_ids", [])) >= 10 and {"abstract", "introduction", "methods",
                                                                    "results", "discussion", "references"} <= secs,
            f"rc={rc} paras={len(idx.get('paragraph_ids', []))} sections={sorted(secs)}")
    C.check("subsections inherit parent section",
            any(b.get("section") == "methods" and "Statistical" in (b.get("section_heading") or "")
                for b in idx.get("blocks", []) if b.get("kind") == "paragraph"),
            f"headings={[b.get('section_heading') for b in idx.get('blocks', []) if b.get('kind') == 'heading'][:12]}")

    rc, so, se = run("parse_comments.py", ["--input", str(inp), "--work", str(w)], env)
    cm = json.loads((w / "comments.json").read_text()) if (w / "comments.json").exists() else {}
    C.check("parse_comments items/subreqs",
            rc == 0 and cm.get("counts", {}).get("items") == 5 and cm.get("counts", {}).get("sub_requirements") == 11
            and cm.get("counts", {}).get("needs_evidence") == 2 and cm.get("reviewers") == ["Reviewer 1", "Reviewer 2"],
            f"rc={rc} counts={cm.get('counts')}")
    ids = {s["id"] for s in cm.get("flattened", [])}
    C.check("subreq ids stable", {"C1.1", "C1.2", "C1.3", "C2.5", "C3.1", "C4.1", "C5.1"} <= ids,
            f"ids={sorted(ids)}")

    write_json(w / "edits.json", {"summary": "selfcheck", "edits": EDITS})
    write_json(w / "responses.json", {"responses": RESPONSES})
    write_json(w / "evidence.json", EVIDENCE)
    rc, so, se = run("apply_edits.py", ["--baseline", str(w / "baseline.md"), "--edits", str(w / "edits.json"),
                                        "--work", str(w), "--outdir", str(out)], env)
    cmap = json.loads((out / "change_map.json").read_text()) if (out / "change_map.json").exists() else {}
    C.check("apply_edits all applied + anchors verified",
            rc == 0 and cmap.get("stats", {}).get("edits_applied") == 9 and cmap.get("stats", {}).get("edits_failed") == 0
            and cmap.get("stats", {}).get("anchors_verified") == 9,
            f"rc={rc} stats={cmap.get('stats')}")
    revised = (out / "revised_manuscript.md").read_text() if (out / "revised_manuscript.md").exists() else ""
    C.check("revised content checks",
            "associated with improved CD8+ T-cell function" in revised
            and "No multiple-comparison correction was applied" in revised
            and "## Ethics statement" in revised and "[3]" in revised
            and "Data are available on reasonable request." not in revised
            and "Two-sided t tests were used" not in revised,
            f"len={len(revised)}")

    rc, so, se = run("build_deliverables.py", ["--work", str(w), "--outdir", str(out), "--input", str(inp)], env)
    C.check("build_deliverables PASS", rc == 0 and "FINALIZE PASS" in so, f"rc={rc} {se.strip()[:100]}")
    res = json.loads((out / "result.json").read_text()) if (out / "result.json").exists() else {}
    C.check("result contract fields",
            res.get("case_id") == "SELFCHECK-REVISION-01" and all(k in res for k in CASE["output_contract"])
            and res.get("deliverable") == "revised_manuscript.md"
            and res.get("evidence_map") == "evidence_checklist.md",
            f"deliverable={res.get('deliverable')} evidence={res.get('evidence_map')} change={res.get('change_log')}")
    for f in ("response_letter.md", "change_map.md", "change_map.json", "edit_results.json", "evidence_checklist.md",
              "evidence.json", "preserved_facts.json", "version_ledger.json", "changes.md", "comments_parsed.json",
              "revised_manuscript.md", "responses.json"):
        if not (out / f).exists():
            C.check(f"deliverable {f}", False, "missing")
    er = json.loads((out / "edit_results.json").read_text()) if (out / "edit_results.json").exists() else {}
    C.check("deliverables exist", all((out / f).exists() and (out / f).stat().st_size > 2 for f in (
        "response_letter.md", "change_map.md", "change_map.json", "edit_results.json", "evidence_checklist.md",
        "evidence.json", "preserved_facts.json", "version_ledger.json", "changes.md", "comments_parsed.json",
        "revised_manuscript.md", "responses.json", "edit_manifest.json")) and len(er.get("applied", [])) == 9, "")
    letter = (out / "response_letter.md").read_text() if (out / "response_letter.md").exists() else ""
    C.check("response letter covers every comment + subreq",
            all(c in letter for c in ("### C1", "### C2", "### C3", "### C4", "### C5"))
            and all(s in letter for s in ("C1.1", "C2.5", "C3.1", "C4.1", "C5.1"))
            and "UNCOVERED" not in letter and "Scope note" in letter,
            f"len={len(letter)}")
    C.check("response anchors located in revised",
            "§methods" in letter and "L25" in letter and "verified" not in letter.split("## Open items")[0].lower(),
            "")
    pf = json.loads((out / "preserved_facts.json").read_text()) if (out / "preserved_facts.json").exists() else {}
    C.check("preserved facts all retained",
            pf.get("summary", {}).get("preserved", 0) >= 10 and pf.get("summary", {}).get("unexplained_missing") == 0,
            f"summary={pf.get('summary')}")
    ledger = json.loads((out / "version_ledger.json").read_text()) if (out / "version_ledger.json").exists() else {}
    C.check("version ledger round 1", len(ledger.get("rounds", [])) == 1
            and ledger.get("revised", {}).get("sha256") and len(ledger.get("rounds", [{}])[0].get("applied_edits", [])) == 9,
            f"rounds={len(ledger.get('rounds', []))}")

    # ---- negatives --------------------------------------------------------
    def build_with(tag, responses=None, evidence=None, edits=None, extra_args=None):
        tagdir = work / tag
        if tagdir.exists():
            shutil.rmtree(tagdir)
        tagdir.mkdir(parents=True)
        args = ["--work", str(w), "--outdir", str(tagdir), "--input", str(inp)]
        if responses is not None:
            p = work / f"{tag}_responses.json"
            write_json(p, {"responses": responses})
            args += ["--responses", str(p)]
        if evidence is not None:
            p = work / f"{tag}_evidence.json"
            write_json(p, evidence)
            args += ["--evidence", str(p)]
        if extra_args:
            args += extra_args
        return run("build_deliverables.py", args, env)

    r_none = copy.deepcopy(RESPONSES)
    r_none[0]["edit_ids"] = []
    rc, so, se = build_with("neg_no_edit", responses=r_none)
    C.check("negative: accepted without edit rejected", rc != 0 and "E_RESPONSE_NO_EDIT" in so, f"rc={rc}")

    r_bad_anchor = copy.deepcopy(RESPONSES)
    r_bad_anchor[0]["anchor"] = "this sentence does not exist in the revised manuscript"
    rc, so, se = build_with("neg_bad_anchor", responses=r_bad_anchor)
    C.check("negative: anchor not in revised rejected", rc != 0 and "E_RESPONSE_ANCHOR" in so, f"rc={rc}")

    r_cover = copy.deepcopy(RESPONSES)
    r_cover[0]["sub_requirement_ids"] = ["C1.1", "C1.2"]  # drops C1.3
    rc, so, se = build_with("neg_coverage", responses=r_cover)
    C.check("negative: uncovered sub-requirement rejected", rc != 0 and "E_COVERAGE" in so, f"rc={rc}")

    r_evidence = copy.deepcopy(RESPONSES)
    for r in r_evidence:
        if r["comment_id"] == "C2" and "C2.5" in r.get("sub_requirement_ids", []):
            r["evidence_ids"] = []
            r["decision"] = "accepted"
            r["limitations"] = ""
            r["response_text"] = "We thank the reviewer and have revised the Data availability statement accordingly (E05)."
    rc, so, se = build_with("neg_evidence", responses=r_evidence,
                            evidence={"items": [e for e in EVIDENCE["items"] if e["id"] != "EV1"]})
    C.check("negative: evidence-needed subreq without evidence rejected", rc != 0 and "E_EVIDENCE_MISSING" in so, f"rc={rc}")

    bad_edits = copy.deepcopy(EDITS)
    bad_edits.append({"id": "EX1", "op": "replace", "find": "This sentence is not in the baseline.",
                      "replace": "x", "comment_ids": ["C1"], "sub_requirement_ids": ["C1.1"], "reason": "test"})
    write_json(w / "bad_edits.json", {"edits": bad_edits})
    rc, so, se = run("apply_edits.py", ["--baseline", str(w / "baseline.md"), "--edits", str(w / "bad_edits.json"),
                                        "--work", str(w), "--outdir", str(work / "bad_out")], env)
    C.check("negative: missing find text rejected", rc != 0 and "E_EDIT_NOT_FOUND" in so, f"rc={rc}")

    amb_edits = copy.deepcopy(EDITS)
    amb_edits.append({"id": "EX2", "op": "replace", "find": "We enrolled 42 patients",
                      "replace": "x", "reason": "test"})
    # make the find ambiguous by duplicating it? "We enrolled 42 patients" occurs once; use "42 patients"
    amb_edits[-1]["find"] = "42 patients"
    write_json(w / "amb_edits.json", {"edits": amb_edits})
    rc, so, se = run("apply_edits.py", ["--baseline", str(w / "baseline.md"), "--edits", str(w / "amb_edits.json"),
                                        "--work", str(w), "--outdir", str(work / "amb_out")], env)
    C.check("negative: ambiguous find rejected", rc != 0 and "E_EDIT_AMBIGUOUS" in so, f"rc={rc}")

    # ---- preserved facts: intentional numeric change with/without documentation ----
    chg_edits = copy.deepcopy(EDITS)
    chg_edits.append({"id": "EX3", "op": "replace_in_paragraph", "target": "P007", "find": "1,240", "replace": "1,340",
                      "comment_ids": ["C2"], "sub_requirement_ids": ["C2.1"],
                      "reason": "correct a transcription error in the baseline results", "evidence_ids": []})
    write_json(w / "chg_edits.json", {"edits": chg_edits})
    chg_w = work / "chg_out"
    rc, so, se = run("apply_edits.py", ["--baseline", str(w / "baseline.md"), "--edits", str(w / "chg_edits.json"),
                                        "--work", str(w), "--outdir", str(chg_w)], env)
    # apply_edits writes revised into chg_w AND work; restore the good state for later builds
    C.check("numeric change applied", rc == 0 and "1,340" in (chg_w / "revised_manuscript.md").read_text()
            and "1,240" not in (chg_w / "revised_manuscript.md").read_text(), f"rc={rc}")
    rc_b, so_b, se_b = run("build_deliverables.py", ["--work", str(w), "--outdir", str(chg_w), "--input", str(inp)], env)
    pf_chg = json.loads((chg_w / "preserved_facts.json").read_text()) if (chg_w / "preserved_facts.json").exists() else {}
    C.check("undocumented numeric change warns",
            rc_b == 0 and "W_FACT_CHANGED" in so_b
            and pf_chg.get("summary", {}).get("changed_undocumented") == 1,
            f"rc={rc_b} summary={pf_chg.get('summary')}")
    chg_edits[-1]["facts_exception"] = "Baseline results mistyped the mean fluorescence intensity (1,240); corrected to 1,340 per the source data table."
    write_json(w / "chg_edits_doc.json", {"edits": chg_edits})
    rc, so, se = run("apply_edits.py", ["--baseline", str(w / "baseline.md"), "--edits", str(w / "chg_edits_doc.json"),
                                        "--work", str(w), "--outdir", str(chg_w)], env)
    rc_b, so_b, se_b = run("build_deliverables.py", ["--work", str(w), "--outdir", str(chg_w), "--input", str(inp)], env)
    pf_doc = json.loads((chg_w / "preserved_facts.json").read_text()) if (chg_w / "preserved_facts.json").exists() else {}
    C.check("documented numeric change accepted",
            rc_b == 0 and "W_FACT_CHANGED" not in so_b
            and pf_doc.get("summary", {}).get("changed_documented") == 1
            and any(c.get("facts_exception") for c in pf_doc.get("changed", [])),
            f"rc={rc_b} summary={pf_doc.get('summary')}")

    # restore good state and test multi-round ledger against the documented-change ledger
    rc, so, se = run("apply_edits.py", ["--baseline", str(w / "baseline.md"), "--edits", str(w / "edits.json"),
                                        "--work", str(w), "--outdir", str(out)], env)
    ledger_prev = work / "ledger_prev.json"
    shutil.copyfile(chg_w / "version_ledger.json", ledger_prev)
    rc_b, so_b, se_b = build_with("round2", extra_args=["--previous-ledger", str(ledger_prev)])
    led2 = json.loads((work / "round2" / "version_ledger.json").read_text()) if (work / "round2" / "version_ledger.json").exists() else {}
    C.check("multi-round ledger appends round + tracks prior commitments",
            rc_b == 0 and len(led2.get("rounds", [])) == 2 and len(led2.get("prior_commitments", [])) >= 9
            and any(pc.get("status") == "retained" for pc in led2.get("prior_commitments", [])),
            f"rc={rc_b} rounds={len(led2.get('rounds', []))} prior={len(led2.get('prior_commitments', []))}")

    total = C.passed + C.failed
    print(f"\nRESULT: {'PASS' if C.failed == 0 else 'FAIL'} ({C.passed}/{total} checks)")
    if C.failed:
        print("failed checks:")
        for l in C.lines:
            if "FAIL" in l:
                print(" ", l)
    return 0 if C.failed == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
