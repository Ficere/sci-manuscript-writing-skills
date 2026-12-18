#!/usr/bin/env python3
"""End-to-end self check on a synthetic case (never a hidden/organizer case).

Builds a self-made manuscript (2 chapters + table + formula + citations + 3 target
paragraphs) and a synthetic source publication, then runs the full workflow:
import -> consistency review -> propose -> accept/reject -> version diff -> rollback ->
reapply -> controlled fault injections -> export -> gate, plus negative tests.

Usage: python3 selfcheck.py --work <scratch dir>   (default: ../work relative to scripts)
"""
from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import mslib as M
import validate as V

SCRIPTS = Path(__file__).resolve().parent
CHECKS = []


def check(cond, msg):
    CHECKS.append((bool(cond), msg))
    print(("  ok   " if cond else "  FAIL ") + msg)


def run(argv, expect=0):
    env = {"PATH": "/usr/bin:/bin:/usr/local/bin", "PYTHONDONTWRITEBYTECODE": "1"}
    import os
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1")
    p = subprocess.run([sys.executable, *[str(a) for a in argv]], capture_output=True, text=True, env=env)
    if expect is not None and p.returncode != expect:
        print("COMMAND FAILED:", " ".join(map(str, argv)))
        print(p.stdout[-3000:])
        print(p.stderr[-3000:])
        raise SystemExit(1)
    return p


MANUSCRIPT = """# 1 Introduction

<!-- SYNTH-P001 -->
Residual activity of thermostable enzymes is usually reported after a fixed incubation, which makes cross-study comparison difficult [1].

<!-- SYNTH-P002 -->
In our assay the enzyme retained 82% residual activity after 30 min at 40 °C, whereas the same preparation retained 64% activity at 50 °C [1].

## 2 Methods and definitions

<!-- SYNTH-P003 -->
Residual activity is defined here as the fraction of initial catalytic rate remaining after incubation, measured with the same substrate batch.

<!-- SYNTH-P004 -->
Samples were incubated in sealed tubes and quenched on ice before the colorimetric readout (Table 1).

| Condition | Time (min) | Residual activity (%) |
|---|---|---|
| 40 °C | 30 | 82 |
| 50 °C | 30 | 64 |

<!-- SYNTH-P005 -->
The Arrhenius estimate below assumes a constant pre-exponential factor:

$$
\\ln k = \\ln A - \\frac{E_a}{RT}
$$

<!-- SYNTH-P006 -->
All runs used three independent preparations [1,2].

## 3 Results and limitations

<!-- SYNTH-P007 -->
We did not test temperatures above 50 °C, so the upper stability boundary remains unresolved.
"""

SOURCE = """Residual activity and thermostability of the synthetic enzyme. In this work, the enzyme retained 82% residual activity after 30 min at 40 °C and 64% activity after 30 min at 50 °C. Residual activity was defined as the fraction of initial catalytic rate remaining after incubation. Samples were quenched on ice before the colorimetric readout. The pre-exponential factor was assumed constant over the tested range.

Limitations: temperatures above 50 °C were not tested, so the upper stability boundary is not established by these data. Earlier reports [1] describe a 45 °C half-life of 12 min, whereas the present data imply a longer half-life at 40 °C; the discrepancy remains unresolved because buffer composition differs between studies.

References: [1] Example et al. 2019, Journal of Synthetic Enzymology, doi:10.0000/example.2019. [2] Other 2021, Journal of Synthetic Enzymology, doi:10.0000/other.2021.
"""

CASE = {
    "case_id": "SYNTH-EDIT-01",
    "topic_title": "学术写作客户端 (synthetic self-check case)",
    "domain": "Synthetic self-made manuscript revision workflow; NOT a hidden or formal case",
    "source": {"paper_id": "SYNTH-PAPER", "title": "Residual activity and thermostability of the synthetic enzyme",
               "doi": "10.0000/synth.example", "source_url": "https://example.invalid/synth"},
    "task_instruction": "Inspect the workorder and add one substantive source-grounded editorial annotation at each target.",
    "output_contract": {"case_id": "原样保留", "deliverable": "可编辑的目标文稿/结构化产物",
                        "preserved_facts": "数字、条件、术语和来源不可凭空改变",
                        "evidence_map": "关键论断到来源定位的映射",
                        "change_log": "修改动作、原因、人工确认项和未解决问题"},
    "organizer_edit_workorder": {
        "id": "SYNTH-WORKORDER-01",
        "target_ids": ["SYNTH-P002", "SYNTH-P004", "SYNTH-P007"],
        "task": "Operate a real local revision workflow on the supplied manuscript. Add one substantive "
                "source-grounded editorial annotation at each target, explaining a scientific condition, "
                "limitation, or traceable clarification. Preserve original paragraph text, tables, formulas, "
                "citations, headings and all unrequested blocks. Use exact source quotations and state uncertainties.",
        "operation_requirements": [
            "Actual import/task receipt", "Propose and individually accept or reject changes",
            "Version comparison and actual rollback/reapplication",
            "Real controlled invalid-operation exceptions with unchanged state",
            "Editable manuscript, original/revised records, evidence map, real export preview"],
        "consistency_scope": "Inspect actual target chapters and related definitions/methods/results.",
        "boundaries": "Minimal offline local CLI workflow; invalid operations are labelled fault injections.",
        "source_fidelity": "Original publication bytes remain unchanged; editorial annotations are distinct.",
    },
}


def find_locator(src_blocks, quote):
    for b in src_blocks:
        if M.find_quote(b["text"], quote):
            return b["locator"]
    raise SystemExit(f"selfcheck fixture quote not found in source: {quote!r}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--work", default="")
    args = ap.parse_args()
    base = Path(args.work).resolve() if args.work else (SCRIPTS.parent.parent / "work").resolve()
    root = base / "_selfcheck"
    if root.exists():
        shutil.rmtree(root)
    inp, work, out = root / "input", root / "work", root / "outputs"
    (inp / "manuscript").mkdir(parents=True)
    (inp / "source").mkdir(parents=True)
    work.mkdir(parents=True)
    M.write_text(inp / "manuscript" / "working_chapters.md", MANUSCRIPT)
    M.write_text(inp / "source" / "paper.txt", SOURCE)
    M.write_text(inp / "task.md", "# Synthetic task\n\nAdd one editorial annotation at each workorder target.\n")
    M.write_json(inp / "case.json", CASE)

    print("[1] probe + import")
    p = run([SCRIPTS / "probe_env.py", inp])
    check(p.returncode == 0 and "python" in p.stdout, "probe_env runs")
    p = run([SCRIPTS / "import_work.py", "--input", inp, "--work", work])
    check("IMPORT OK" in p.stdout, "import_work reports IMPORT OK")
    ir = M.read_json(work / "ir.json")
    src_blocks = M.read_json(work / "source_blocks.json")
    check(ir["target_map"] == {"SYNTH-P002": "working_chapters-B0003",
                               "SYNTH-P004": "working_chapters-B0005",
                               "SYNTH-P007": "working_chapters-B0009"} or
          all(ir["target_map"].get(t) for t in ir["targets"]),
          f"all 3 target ids mapped to paragraph blocks ({ir['target_map']})")
    check(len(src_blocks) >= 3, f"source blocks extracted ({len(src_blocks)})")
    check((work / "receipts" / "import_receipt.json").exists(), "import receipt written")
    blocks = {b["block_id"]: b for b in ir["blocks"]}
    p003 = next(b["block_id"] for b in ir["blocks"] if "SYNTH-P003" in b["target_markers"])
    p002 = next(b["block_id"] for b in ir["blocks"] if "SYNTH-P002" in b["target_markers"])
    p004 = next(b["block_id"] for b in ir["blocks"] if "SYNTH-P004" in b["target_markers"])

    q_definition = "Residual activity was defined as the fraction of initial catalytic rate remaining after incubation"
    q_quench = "Samples were quenched on ice before the colorimetric readout"
    q_82 = "the enzyme retained 82% residual activity after 30 min at 40 °C"
    q_conflict = ("Earlier reports [1] describe a 45 °C half-life of 12 min, whereas the present data imply a "
                  "longer half-life at 40 °C; the discrepancy remains unresolved because buffer composition "
                  "differs between studies")
    q_limitation = ("temperatures above 50 °C were not tested, so the upper stability boundary is not "
                    "established by these data")
    q_refs = "References: [1] Example et al. 2019, Journal of Synthetic Enzymology, doi:10.0000/example.2019."
    loc = {k: find_locator(src_blocks, v) for k, v in {
        "definition": q_definition, "quench": q_quench, "q82": q_82,
        "conflict": q_conflict, "limitation": q_limitation, "refs": q_refs}.items()}

    print("[2] consistency review")
    cr = {
        "inspection_scope": {"targets": ir["targets"],
                             "related_locators": [loc["definition"], "MS:" + p003, "MS:" + p004,
                                                  loc["conflict"], loc["limitation"], loc["refs"]],
                             "note": "Target paragraphs were read with the definitions/methods/results "
                                     "chapters and the corresponding source paragraphs."},
        "terminology": [{
            "term": "residual activity", "definition": "fraction of initial catalytic rate remaining after incubation",
            "uses": [{"locator": loc["definition"], "quote": q_definition},
                     {"locator": "MS:" + p003,
                      "quote": "Residual activity is defined here as the fraction of initial catalytic rate remaining after incubation"}],
            "applies_to": ir["targets"], "consistent": True,
            "note": "The working chapter and the source use the same definition; the 82%/64% values are percentages of residual activity."}],
        "reference_anchors": [{"label": "[1]", "locator": loc["refs"], "quote": q_refs,
                               "applies_to": ["SYNTH-P002"], "note": "Citation [1] anchors the 82%/64% values."}],
        "scientific_conditions": [
            {"condition": "samples quenched on ice before colorimetric readout", "locator": loc["quench"],
             "quote": q_quench, "affects_targets": ["SYNTH-P004"]},
            {"condition": "measured residual activity depends on the stated assay definition",
             "locator": loc["definition"], "quote": q_definition, "affects_targets": ["SYNTH-P002"]}],
        "source_conflicts": [{
            "topic": "40 °C half-life discrepancy",
            "statements": [{"locator": loc["conflict"], "quote": q_conflict},
                           {"locator": "MS:" + p002,
                            "quote": "In our assay the enzyme retained 82% residual activity after 30 min at 40 °C, whereas the same preparation retained 64% activity at 50 °C [1]."}],
            "resolution": "unresolved",
            "note": "Buffer composition differs between studies and is not specified in the supplied material.",
            "affects_targets": ["SYNTH-P002", "SYNTH-P004"]}],
    }
    M.write_json(work / "consistency_review.json", cr)

    print("[3] propose + accept/reject")
    proposals = [
        {"change_id": "E01", "target_id": "SYNTH-P002", "action": "annotate",
         "annotation": "The reported residual activity values are conditional on the assay definition used in this work: "
                       "residual activity is the fraction of initial catalytic rate remaining after incubation, and samples "
                       "were quenched on ice before the colorimetric readout. This editorial note does not alter the original "
                       "82% and 64% values; it records the measurement conditions needed to compare them with other studies.",
         "classification": "scientific_condition",
         "basis": "The source defines residual activity and describes the quench step, whereas the target reports "
                  "82% and 64% without restating those conditions.",
         "certainty": "supported", "unresolved": "none",
         "source_evidence": [{"locator": loc["definition"], "quote": q_definition},
                             {"locator": loc["quench"], "quote": q_quench}],
         "context_check": {"locators": ["MS:" + p003, loc["definition"]],
                           "reason": "Checked the working definition of residual activity in section 2 and the source "
                                     "definition paragraph to confirm the term is used consistently."}},
        {"change_id": "E02", "target_id": "SYNTH-P002", "action": "annotate",
         "annotation": "An alternative editorial note: the original assay reports 82% residual activity at 40 °C and 64% "
                       "at 50 °C after 30 min, values that the source also reports; this note adds no new measurements and "
                       "flags that the buffer composition was not stated in the supplied target paragraph.",
         "classification": "limitation",
         "basis": "Alternative wording for the same target; rejected in favor of the definition-grounded note.",
         "certainty": "supported", "unresolved": "none",
         "source_evidence": [{"locator": loc["q82"], "quote": q_82}],
         "context_check": {"locators": ["MS:" + p003],
                           "reason": "Compared the alternative wording with the definition paragraph before deciding it "
                                     "was less informative than the accepted annotation."}},
        {"change_id": "E03", "target_id": "SYNTH-P004", "action": "annotate",
         "annotation": "The Table 1 readout conditions should be read together with the source's unresolved discrepancy: "
                       "earlier reports describe a 45 °C half-life of 12 min, whereas these data imply a longer half-life "
                       "at 40 °C, which the source attributes to different buffer compositions. This note is marked "
                       "uncertain because the supplied material does not settle this conflict.",
         "classification": "scientific_condition",
         "basis": "The target describes the readout only; the source records a conflicting half-life statement that "
                  "affects how the table values can be compared with earlier work.",
         "certainty": "uncertain",
         "uncertainty_note": "Buffer composition is not specified in the supplied material, so the source conflict cannot be resolved here.",
         "unresolved": "Conflict between the earlier reported 45 °C half-life and the present 40 °C data remains unresolved.",
         "source_evidence": [{"locator": loc["quench"], "quote": q_quench},
                             {"locator": loc["conflict"], "quote": q_conflict}],
         "context_check": {"locators": ["MS:" + p002, loc["conflict"]],
                           "reason": "Compared the Table 1 readout described in section 2 with the target results paragraph "
                                     "and the source conflict paragraph."}},
        {"change_id": "E04", "target_id": "SYNTH-P007", "action": "annotate",
         "annotation": "This limitation is consistent with the source, which states that temperatures above 50 °C were not "
                       "tested, so the upper stability boundary is not established by these data. The original paragraph is "
                       "preserved; the annotation only records the source boundary and does not extrapolate stability beyond "
                       "the tested range.",
         "classification": "limitation",
         "basis": "The source limitations paragraph states the same boundary as the target paragraph; the annotation "
                  "traces the claim to the source without extrapolating.",
         "certainty": "supported", "unresolved": "none",
         "source_evidence": [{"locator": loc["limitation"], "quote": q_limitation}],
         "context_check": {"locators": [loc["limitation"], "MS:" + p004],
                           "reason": "Compared the stated limitation with the tested conditions recorded in section 2 and "
                                     "the source limitations paragraph."}},
    ]
    M.write_json(work / "proposals.json", proposals)
    p = run([SCRIPTS / "track.py", "propose", "--work", work, "--changes", work / "proposals.json"])
    check("PROPOSE OK" in p.stdout and "4 proposals" in p.stdout, "propose validates all 4 proposals")

    p = run([SCRIPTS / "track.py", "accept", "--work", work, "--change", "E01", "--reason", "definition-grounded note"])
    check("ACCEPT OK" in p.stdout and "version 2" in p.stdout, "accept E01 creates version 2")
    p = run([SCRIPTS / "track.py", "reject", "--work", work, "--change", "E02", "--reason", "overlaps accepted note; less specific"])
    check("REJECT OK" in p.stdout, "reject E02 records a decision without changing state")
    p = run([SCRIPTS / "track.py", "accept", "--work", work, "--change", "E03", "--reason", "flags unresolved conflict"])
    check("version 3" in p.stdout, "accept E03 creates version 3")
    p = run([SCRIPTS / "track.py", "accept", "--work", work, "--change", "E04", "--reason", "source-grounded limitation"])
    check("version 4" in p.stdout, "accept E04 creates version 4")
    p = run([SCRIPTS / "track.py", "status", "--work", work])
    check("NOT ANNOTATED" not in p.stdout and p.stdout.count("accepted E") == 3, "status shows all 3 targets annotated")
    state = M.read_json(work / "state.json")
    check(state["accepted"] == ["E01", "E03", "E04"] and state["rejected"] == ["E02"], "state accepted/rejected sets correct")

    print("[4] version diff / rollback / reapply")
    p = run([SCRIPTS / "versioning.py", "verify", "--work", work])
    check("VERIFY PASS" in p.stdout, "version hashes re-render (verify PASS)")
    p = run([SCRIPTS / "versioning.py", "diff", "--work", work, "--from", "1", "--to", "4",
             "--out", work / "version_diff_1_4.md"])
    check("DIFF OK" in p.stdout and (work / "version_diff_1_4.md").exists(), "diff v1->v4 written")
    d = M.read_text(work / "version_diff_1_4.md")
    check("annotations added: E01, E03, E04" in d and "EDITORIAL-ANNOTATION:BEGIN" in d, "diff lists added annotations")
    v4_sha = [v for v in M.read_json(work / "versions.json") if v["version"] == 4][0]["content_sha256"]
    p = run([SCRIPTS / "versioning.py", "rollback", "--work", work, "--to", "1", "--reason", "selfcheck rollback to imported base"])
    check("ROLLBACK OK" in p.stdout and "content = v1" in p.stdout, "rollback to v1 creates v5 with v1 content")
    check(M.read_json(work / "state.json")["accepted"] == [], "state after rollback has no accepted annotations")
    p = run([SCRIPTS / "versioning.py", "reapply", "--work", work, "--from", "4", "--reason", "selfcheck reapply v4 changes"])
    check("REAPPLY OK" in p.stdout and "v6" in p.stdout, "reapply v4 changes creates v6")
    versions = M.read_json(work / "versions.json")
    check(len(versions) == 6, "6 versions recorded (import, 3 accepts, rollback, reapply)")
    check(versions[-1]["content_sha256"] == v4_sha, "reapplied version reproduces v4 content hash byte-for-byte")
    check(versions[-1]["accepted"] == ["E01", "E03", "E04"], "reapplied accepted set equals v4")
    check(all(v.get("verified_against_source", True) for v in versions), "rollback/reapply marked verified against source")

    print("[5] controlled fault injections")
    p = run([SCRIPTS / "faults.py", "--work", work])
    fi = M.read_json(work / "fault_injections.json")
    check("FAULTS PASS" in p.stdout and fi["status"] == "pass", "faults.py PASS")
    check(fi["faults_executed"] >= 5, f"at least 5 controlled faults executed ({fi['faults_executed']})")
    check(all(f["error_matched"] and f["unchanged"] for f in fi["faults"]), "every fault raised the expected error and left state unchanged")
    check(fi["real_state_unchanged"] is True, "real work state unchanged by sandbox fault injections")
    codes = " ".join(f["expected_error"] for f in fi["faults"])
    for code in ("E_UNKNOWN_CHANGE", "E_ALREADY_ACCEPTED", "E_ACCEPTED_CANNOT_REJECT", "E_VERSION_NOT_FOUND",
                 "E_NOTHING_TO_REAPPLY", "E_TARGET_ALREADY_ANNOTATED", "E_ALREADY_REJECTED", "E_REJECTED_NEEDS_RECONSIDER"):
        check(code in codes, f"fault injection covers {code}")

    print("[6] export + gate")
    p = run([SCRIPTS / "export.py", "--work", work, "--outputs", out])
    check("EXPORT PASS" in p.stdout and "status=ok" in p.stdout, "export.py PASS with status=ok")
    for f in ("result.json", "revised_manuscript.md", "original_manuscript.md", "evidence_map.json",
              "preserved_facts.json", "consistency_review.json", "change_log.json", "version_history.json",
              "edit_receipts.json", "diff_report.md", "preview.html", "fault_injections.json",
              "uncertainties.json", "annotations.json"):
        check((out / f).exists(), f"output {f} exists")
    res = M.read_json(out / "result.json")
    check(res["case_id"] == "SYNTH-EDIT-01" and res["status"] == "ok", "result.json case_id/status correct")
    contract = CASE["output_contract"]
    check(all(k == "case_id" or (out / res[k]).exists() for k in contract), "result.json maps every output_contract field to an existing file")
    check(res["deliverable"] == "revised_manuscript.md" and res["evidence_map"] == "evidence_map.json"
          and res["change_log"] == "change_log.json", "contract fields mapped to the expected artifacts")
    rev_path = out / "revised" / "manuscript" / "working_chapters.md"
    rev_text = M.read_text(rev_path)
    clean, anns = M.strip_annotations(rev_text)
    check(clean == MANUSCRIPT, "stripping annotation blocks restores the exact original manuscript bytes")
    check(sorted(a["change_id"] for a in anns) == ["E01", "E03", "E04"], "revised manuscript has 3 marked annotations")
    check(M.read_text(out / "original" / "manuscript" / "working_chapters.md") == MANUSCRIPT, "original copy is byte-identical")
    for preserved in ("| 40 °C | 30 | 82 |", "$$", "\\frac{E_a}{RT}", "[1,2]"):
        check(preserved in rev_text, f"tables/formulas/citations preserved: {preserved!r}")
    check("> **Editorial annotation E01" in rev_text and "not part of the original publication" in rev_text,
          "annotation is clearly labelled as editorial, not original")
    check("Samples were incubated in sealed tubes" in M.read_text(out / "preview.html"), "preview.html contains original paragraph")
    check("Editorial annotation E01" in M.read_text(out / "preview.html"), "preview.html contains annotation")
    em = M.read_json(out / "evidence_map.json")
    check(len(em["annotations"]) == 3 and all(a["source_evidence"] and a["context_check"] for a in em["annotations"]),
          "evidence map has evidence + context_check for every annotation")
    cl = M.read_json(out / "change_log.json")
    check(len(cl["decisions"]) >= 5 and any(d["action"] == "rollback" for d in cl["decisions"]), "change log includes decisions and rollback")
    check(len(cl["human_confirmations"]) >= 2, "change log lists human confirmations (uncertainty + unresolved conflict)")
    vh = M.read_json(out / "version_history.json")
    check(vh["current_version"] == 6 and len(vh["versions"]) == 6, "version history ends at v6 with 6 versions")
    check(M.read_json(out / "fault_injections.json")["status"] == "pass", "fault injection record exported")

    print("[7] negative tests")
    # 7a bad quote rejected at propose
    bad = json.loads(json.dumps(proposals[0]))
    bad["change_id"] = "BAD-QUOTE"
    bad["source_evidence"][0]["quote"] = "This sentence was deliberately altered and never appears in the source material."
    pth = work / "_bad_quote.json"
    M.write_json(pth, [bad])
    p = run([SCRIPTS / "track.py", "propose", "--work", work, "--changes", pth], expect=2)
    check("not found verbatim" in (p.stdout + p.stderr), "propose rejects a non-verbatim source quote")
    pth.unlink()
    # 7b invented number rejected
    bad2 = json.loads(json.dumps(proposals[0]))
    bad2["change_id"] = "BAD-NUM"
    bad2["annotation"] += " The preparation also gains 98765 units of unexpected activity."
    pth = work / "_bad_num.json"
    M.write_json(pth, [bad2])
    p = run([SCRIPTS / "track.py", "propose", "--work", work, "--changes", pth], expect=2)
    check("introduces numbers not present" in (p.stdout + p.stderr), "propose rejects an invented number")
    pth.unlink()
    # 7c unknown target rejected
    bad3 = json.loads(json.dumps(proposals[0]))
    bad3["change_id"] = "BAD-TARGET"
    bad3["target_id"] = "SYNTH-999"
    pth = work / "_bad_target.json"
    M.write_json(pth, [bad3])
    p = run([SCRIPTS / "track.py", "propose", "--work", work, "--changes", pth], expect=2)
    check("not in the organizer workorder" in (p.stdout + p.stderr), "propose rejects a target outside the workorder")
    pth.unlink()
    # 7d tampered revised output fails preservation gate
    neg_out = root / "outputs_tampered"
    if neg_out.exists():
        shutil.rmtree(neg_out)
    shutil.copytree(out, neg_out)
    tam = M.read_text(neg_out / "revised" / "manuscript" / "working_chapters.md").replace(
        "retained 82% residual activity", "retained 99% residual activity")
    M.write_text(neg_out / "revised" / "manuscript" / "working_chapters.md", tam)
    p = run([SCRIPTS / "validate.py", "--work", work, "--outputs", neg_out], expect=2)
    check("not the original text plus marked annotations" in (p.stdout + p.stderr),
          "gate rejects a revised manuscript whose original text was altered")
    # 7e non-verbatim consistency quote fails validation
    neg_work = root / "work_bad_review"
    if neg_work.exists():
        shutil.rmtree(neg_work)
    neg_work.mkdir()
    for f in ("ir.json", "source_blocks.json", "proposals.json", "proposal_store.json", "state.json",
              "versions.json", "decisions.jsonl", "target_map.json", "fault_injections.json"):
        if (work / f).exists():
            shutil.copy2(work / f, neg_work / f)
    cr_bad = json.loads(json.dumps(cr))
    cr_bad["terminology"][0]["uses"][0]["quote"] = "A fabricated definition that is not in the source at all."
    M.write_json(neg_work / "consistency_review.json", cr_bad)
    p = run([SCRIPTS / "validate.py", "--work", neg_work], expect=2)
    check("quote is not verbatim" in (p.stdout + p.stderr), "gate rejects a consistency review with a non-verbatim quote")
    # 7f missing fault injection record fails validation
    (neg_work / "fault_injections.json").unlink()
    p = run([SCRIPTS / "validate.py", "--work", neg_work], expect=2)
    check("fault_injections.json missing" in (p.stdout + p.stderr), "gate requires controlled fault-injection records")
    # 7g export refuses to run when an accepted annotation is invalid
    neg_work2 = root / "work_bad_accepted"
    if neg_work2.exists():
        shutil.rmtree(neg_work2)
    shutil.copytree(neg_work, neg_work2)
    M.write_json(neg_work2 / "consistency_review.json", cr)  # restore good review
    shutil.copy2(work / "fault_injections.json", neg_work2 / "fault_injections.json")
    store = M.read_json(neg_work2 / "proposal_store.json")
    store["E01"]["proposal"]["source_evidence"][0]["quote"] = "A quote that the source never contained."
    M.write_json(neg_work2 / "proposal_store.json", store)
    p = run([SCRIPTS / "export.py", "--work", neg_work2, "--outputs", root / "outputs_bad"], expect=2)
    check("EXPORT FAILED" in (p.stdout + p.stderr), "export gate blocks an accepted annotation with broken evidence")

    passed = sum(1 for c, _ in CHECKS if c)
    failed = [m for c, m in CHECKS if not c]
    print()
    for m in failed:
        print("FAILED:", m)
    print(f"RESULT: {'PASS' if not failed else 'FAIL'} ({passed}/{len(CHECKS)} checks)")
    sys.exit(0 if not failed else 2)


if __name__ == "__main__":
    main()
