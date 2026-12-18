# Response to reviewers (draft)

**Manuscript:** Interleukin-6 blockade restores CD8+ T-cell function in solid tumors
**Baseline:** `baseline.md` (sha256 6b9be47cf3a907ba) → **Revised:** `revised_manuscript.md` (sha256 065130fb5483a6ac)
**Coverage:** 5 comments · 11 sub-requirements · 6 responses · 9 applied edits · 4 evidence items

> Scope note: this is a controlled revision exercise on the designated baseline and the supplied comment summary. The comment text below is quoted from the supplied summary, not a claim about verbatim journal correspondence; no new experiments, journal acceptance or author actions are claimed beyond what `evidence.json` records. Any item marked not available is listed with its reason.

## Summary matrix

| Comment | Sub-req | Decision | Tone | Edits | Evidence | Response (first 60 chars) |
|---|---|---|---|---|---|---|
| C1 | C1.1 | Accepted (已修改) | accepting (接受) | E01, E02, E03 | EV4 | We thank the reviewer for this important point. We have temp |
| C1 | C1.2 | Accepted (已修改) | accepting (接受) | E01, E02, E03 | EV4 | We thank the reviewer for this important point. We have temp |
| C1 | C1.3 | Accepted (已修改) | accepting (接受) | E01, E02, E03 | EV4 | We thank the reviewer for this important point. We have temp |
| C2 | C2.1 | Accepted (已修改) | accepting (接受) | E04 | — | We agree that the statistical reporting was incomplete. The  |
| C2 | C2.2 | Accepted (已修改) | accepting (接受) | E04 | — | We agree that the statistical reporting was incomplete. The  |
| C2 | C2.3 | Accepted (已修改) | accepting (接受) | E04 | — | We agree that the statistical reporting was incomplete. The  |
| C2 | C2.4 | Accepted (已修改) | accepting (接受) | E04 | — | We agree that the statistical reporting was incomplete. The  |
| C2 | C2.5 | Partially accepted (部分采纳) | accepting (接受) | E05 | EV1 | We agree that raw data and analysis code should be publicly  |
| C3 | C3.1 | Partially accepted (部分采纳) | accepting (接受) | E06 | EV2 | We have added a new Ethics statement section covering instit |
| C4 | C4.1 | Accepted (已修改) | accepting (接受) | E07, E08 | EV3 | We thank the reviewer for pointing us to this work. We now c |
| C5 | C5.1 | Accepted (已修改) | accepting (接受) | E09 | — | We have revised the opening of the Abstract to state that th |

## Point-by-point responses

### C1 — Reviewer 1 · clarity · minor

> The claim that IL-6 blockade "reverses T-cell exhaustion" is overstated. Please temper the causal language in the Abstract, Results and Discussion, and (a) distinguish correlation from causation and (b) add a limitation about the small cohort.

**Sub-requirements parsed:**
- `C1.1` (rewrite): The claim that IL-6 blockade "reverses T-cell exhaustion" is overstated.
- `C1.2` (clarify): distinguish correlation from causation
- `C1.3` (other): add a limitation about the small cohort.

**Response (Accepted (已修改) · accepting (接受); covers C1.1, C1.2, C1.3):**

We thank the reviewer for this important point. We have tempered the causal language in the Abstract, Results and Discussion, replacing "reverses T-cell exhaustion" with association language. The Discussion now states explicitly that the cohort was small (n = 42) and single-arm, so causality and generalizability remain uncertain (E01–E03).

**Changes in the revised manuscript:**
- `E01` (replace) → §abstract · P001 · L5–5 — "We conclude that IL-6 blockade is associated with improved CD8+ T-cell function; the small sample size limits causal inference."
- `E02` (replace) → §results · P009 · L38–38 — "These results show that IL-6 blockade is associated with reduced markers of exhaustion; causality cannot be established from this single-arm"
- `E03` (replace) → §discussion · P010 · L42–42 — "Our findings suggest that IL-6 blockade may improve CD8+ T-cell function. Because the cohort was small (n = 42) and single-arm, causality an"

**Evidence:**
- `EV4` [provided/text] Causal claims tempered in Abstract, Results and Discussion; small-cohort limitation added (materials/manuscript-baseline.md)

### C2 — Reviewer 1 · data · major

> The statistical analysis is not sufficiently described. (1) Report the exact test used for each comparison and (2) describe the multiple-comparison correction; if none was applied, state this explicitly. (3) Please provide the raw data and analysis code in a public repository.

**Sub-requirements parsed:**
- `C2.1` (statement): The statistical analysis is not sufficiently described.
- `C2.2` (other): Report the exact test used for each comparison
- `C2.3` (clarify): describe the multiple-comparison correction
- `C2.4` (clarify): if none was applied, state this explicitly.
- `C2.5` (add_data, evidence=data): (3) Please provide the raw data and analysis code in a public repository.

**Response (Accepted (已修改) · accepting (接受); covers C2.1, C2.2, C2.3, C2.4):**

We agree that the statistical reporting was incomplete. The Statistical analysis section now names the two-sided Welch t tests used for every between-group comparison, states explicitly that no multiple-comparison correction was applied, and reports effect sizes with 95% confidence intervals for each comparison (E04).

**Changes in the revised manuscript:**
- `E04` (replace) → §methods · P006 · L25–25 — "Two-sided Welch t tests were used for all between-group comparisons; p < 0.05 was considered significant. No multiple-comparison correction"

**Response (Partially accepted (部分采纳) · accepting (接受); covers C2.5):**

We agree that raw data and analysis code should be publicly available. We have replaced the on-request statement with an explicit public-repository commitment (E05). However, no repository identifier is present in the supplied materials, so the deposit itself has not been performed here and the identifier must be added by the authors before submission.

**Changes in the revised manuscript:**
- `E05` (replace) → §data_availability · P011 · L46–46 — "Data and analysis code will be deposited in a public repository; the repository identifier will be added by the authors before submission."

**Evidence:**
- `EV1` [planned/data] Public repository deposit of raw flow-cytometry data and analysis code (materials/reviewer-comments.md) — cannot do: No repository identifier or deposit record is present in the supplied materials; authors must deposit the data and add the DOI.

**Limitations / open items:** Repository deposit and DOI pending author action; only the commitment statement is in the revised manuscript.

### C3 — Reviewer 1 · ethics · minor

> The ethics statement is missing: please add the institutional review board approval number and informed-consent statement, and confirm that animal experiments were approved.

**Response (Partially accepted (部分采纳) · accepting (接受); covers C3.1):**

We have added a new Ethics statement section covering institutional review board approval and written informed consent for participants and approval of animal experiments (E06). The approval numbers are not present in the supplied baseline materials, so they are flagged as placeholders to be confirmed by the authors.

**Changes in the revised manuscript:**
- `E06` (insert_after_section) → §ethics · P008 · L33–33 — "The study protocol was approved by the institutional review board (approval number to be confirmed by the authors). All participants provide"

**Evidence:**
- `EV2` [partial/other] IRB approval number, informed-consent statement and animal-ethics approval (materials/reviewer-comments.md) — cannot do: Approval numbers are not present in the supplied baseline; placeholders marked '[to be confirmed by the authors]' were inserted.

**Limitations / open items:** IRB and animal-committee approval numbers are missing from the supplied materials and remain to be confirmed by the authors.

### C4 — Reviewer 2 · citation · major

> Please cite prior work on IL-6 and checkpoint blockade, for example the 2020 Clinical Cancer Research study, and discuss how the current findings extend it.

**Response (Accepted (已修改) · accepting (接受); covers C4.1):**

We thank the reviewer for pointing us to this work. We now cite prior work on IL-6 signaling and checkpoint blockade resistance in the Introduction and explain how our study extends it by measuring CD8+ T-cell function during IL-6 blockade in patients (E07), and we have added reference [3] (E08).

**Changes in the revised manuscript:**
- `E07` (insert_after_paragraph) → §introduction · P003 · L11–11 — "Prior work on IL-6 signaling and checkpoint blockade resistance has been reported [3]; here we extend those observations by measuring CD8+ T"
- `E08` (insert_after_section) → §references · P014 · L54–54 — "[3] Clinical Cancer Research (2020) study on IL-6 signaling and checkpoint blockade (full citation details to be confirmed by the authors)."

**Evidence:**
- `EV3` [partial/citation] Citation of the 2020 Clinical Cancer Research study on IL-6 and checkpoint blockade (materials/reviewer-comments.md) — cannot do: Full bibliographic details (authors, title, volume, pages, DOI) were not supplied; reference [3] is a placeholder to be completed by the authors.

**Limitations / open items:** Full bibliographic details of the 2020 Clinical Cancer Research study were not supplied in the baseline materials; reference [3] is a placeholder that must be completed by the authors.

### C5 — Reviewer 2 · other · minor

> Minor: the Abstract would benefit from a clear statement of the study design.

**Response (Accepted (已修改) · accepting (接受); covers C5.1):**

We have revised the opening of the Abstract to state that this was a single-arm, open-label study (E09).

**Changes in the revised manuscript:**
- `E09` (replace) → §abstract · P001 · L5–5 — "In this single-arm, open-label study, we show that anti-IL-6 treatment increased IFN-γ+ CD8+ T cells in patients with solid tumors."

---

## Open items and human confirmation

- C2 (C2.5): Repository deposit and DOI pending author action; only the commitment statement is in the revised manuscript.
- C3 (C3.1): IRB and animal-committee approval numbers are missing from the supplied materials and remain to be confirmed by the authors.
- C4 (C4.1): Full bibliographic details of the 2020 Clinical Cancer Research study were not supplied in the baseline materials; reference [3] is a placeholder that must be completed by the authors.
- evidence EV1 [planned]: Public repository deposit of raw flow-cytometry data and analysis code — No repository identifier or deposit record is present in the supplied materials; authors must deposit the data and add the DOI.
- evidence EV2 [partial]: IRB approval number, informed-consent statement and animal-ethics approval — Approval numbers are not present in the supplied baseline; placeholders marked '[to be confirmed by the authors]' were inserted.
- evidence EV3 [partial]: Citation of the 2020 Clinical Cancer Research study on IL-6 and checkpoint blockade — Full bibliographic details (authors, title, volume, pages, DOI) were not supplied; reference [3] is a placeholder to be completed by the authors.

## Files

- `revised_manuscript.md` — editable revised manuscript (diff baseline shown in `change_map.md`)
- `change_map.json` / `change_map.md` — per-edit baseline → revised locations (paragraph id, section, line range, quote)
- `evidence.json` / `evidence_checklist.md` — evidence register with status and reasons where not available
- `preserved_facts.json` — numbers/units/citations preserved or intentionally changed (with justification)
- `version_ledger.json` — baseline/revised hashes and round record
- `result.json` — case_id + every output_contract field

