# Revision diff report

- case: `SYNTH-EDIT-01`
- generated: 2026-12-18T23:24:02Z
- targets: 3; annotated: 3
- accepted annotations: E01, E03, E04
- current version: v6 (content sha256 `3a5251d1f1c35096eecc45c1a3d775d1af8bfbdf130bd6de67bc43269a7a0e29`)

Original paragraph text is never rewritten: each annotation is an inserted, clearly marked editorial block after its target paragraph (or a new `editorial_annotations` item for JSON chapters).

## Target-by-target changes

### Target SYNTH-P002 — annotated E01

Original block (unchanged):

> In our assay the enzyme retained 82% residual activity after 30 min at 40 °C, whereas the same preparation retained 64% activity at 50 °C [1].

Inserted editorial annotation:

The reported residual activity values are conditional on the assay definition used in this work: residual activity is the fraction of initial catalytic rate remaining after incubation, and samples were quenched on ice before the colorimetric readout. This editorial note does not alter the original 82% and 64% values; it records the measurement conditions needed to compare them with other studies.

- Evidence `SRC:source/paper.txt#S0001`: "Residual activity was defined as the fraction of initial catalytic rate remaining after incubation"
- Evidence `SRC:source/paper.txt#S0001`: "Samples were quenched on ice before the colorimetric readout"
- Cross-checked: MS:working_chapters-B0005, SRC:source/paper.txt#S0001 — Checked the working definition of residual activity in section 2 and the source definition paragraph to confirm the term is used consistently.
- Certainty: supported; unresolved: none

### Target SYNTH-P004 — annotated E03

Original block (unchanged):

> Samples were incubated in sealed tubes and quenched on ice before the colorimetric readout (Table 1).

Inserted editorial annotation:

The Table 1 readout conditions should be read together with the source's unresolved discrepancy: earlier reports describe a 45 °C half-life of 12 min, whereas these data imply a longer half-life at 40 °C, which the source attributes to different buffer compositions. This note is marked uncertain because the supplied material does not settle this conflict.

- Evidence `SRC:source/paper.txt#S0001`: "Samples were quenched on ice before the colorimetric readout"
- Evidence `SRC:source/paper.txt#S0002`: "Earlier reports [1] describe a 45 °C half-life of 12 min, whereas the present data imply a longer half-life at 40 °C; the discrepancy remains unresolved because buffer composition differs between studies"
- Cross-checked: MS:working_chapters-B0003, SRC:source/paper.txt#S0002 — Compared the Table 1 readout described in section 2 with the target results paragraph and the source conflict paragraph.
- Certainty: uncertain; unresolved: Conflict between the earlier reported 45 °C half-life and the present 40 °C data remains unresolved.

### Target SYNTH-P007 — annotated E04

Original block (unchanged):

> We did not test temperatures above 50 °C, so the upper stability boundary remains unresolved.

Inserted editorial annotation:

This limitation is consistent with the source, which states that temperatures above 50 °C were not tested, so the upper stability boundary is not established by these data. The original paragraph is preserved; the annotation only records the source boundary and does not extrapolate stability beyond the tested range.

- Evidence `SRC:source/paper.txt#S0002`: "temperatures above 50 °C were not tested, so the upper stability boundary is not established by these data"
- Cross-checked: SRC:source/paper.txt#S0002, MS:working_chapters-B0006 — Compared the stated limitation with the tested conditions recorded in section 2 and the source limitations paragraph.
- Certainty: supported; unresolved: none

## Version lineage

| version | op | parent | change | accepted | content sha256 |
|---|---|---|---|---|---|
| v1 | import | None |  |  | `e7c2c77e99478016` |
| v2 | accept | 1 | E01 | E01 | `a034ba5be9fe176e` |
| v3 | accept | 2 | E03 | E01,E03 | `09624e7132792fd6` |
| v4 | accept | 3 | E04 | E01,E03,E04 | `3a5251d1f1c35096` |
| v5 | rollback | 4 |  |  | `e7c2c77e99478016` |
| v6 | reapply | 5 |  | E01,E03,E04 | `3a5251d1f1c35096` |

