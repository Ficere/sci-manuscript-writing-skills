# Version diff v1 -> v4

- from: v1 (import) sha=e7c2c77e994780167d32defc001d1559f4a0424d18d3f51aab2ddaf405b97acf
- to:   v4 (accept:E04) sha=3a5251d1f1c35096eecc45c1a3d775d1af8bfbdf130bd6de67bc43269a7a0e29
- annotations added: E01, E03, E04
- annotations removed: (none)
- content identical: False

## Unified diff (working chapters)

```diff
--- a/manuscript/working_chapters.md
+++ b/manuscript/working_chapters.md
@@ -6,4 +6,17 @@
 <!-- SYNTH-P002 -->
 In our assay the enzyme retained 82% residual activity after 30 min at 40 °C, whereas the same preparation retained 64% activity at 50 °C [1].
+<!-- EDITORIAL-ANNOTATION:BEGIN id=E01 target=SYNTH-P002 -->
+
+> **Editorial annotation E01 (target SYNTH-P002, scientific_condition) — not part of the original publication**
+>
+> The reported residual activity values are conditional on the assay definition used in this work: residual activity is the fraction of initial catalytic rate remaining after incubation, and samples were quenched on ice before the colorimetric readout. This editorial note does not alter the original 82% and 64% values; it records the measurement conditions needed to compare them with other studies.
+>
+> - Evidence 1: `SRC:source/paper.txt#S0001` — "Residual activity was defined as the fraction of initial catalytic rate remaining after incubation"
+> - Evidence 2: `SRC:source/paper.txt#S0001` — "Samples were quenched on ice before the colorimetric readout"
+> - Certainty: supported
+> - Unresolved: none
+> - Cross-checked: MS:working_chapters-B0005, SRC:source/paper.txt#S0001 — Checked the working definition of residual activity in section 2 and the source definition paragraph to confirm the term is used consistently.
+
+<!-- EDITORIAL-ANNOTATION:END id=E01 -->
 
 ## 2 Methods and definitions
@@ -14,4 +27,17 @@
 <!-- SYNTH-P004 -->
 Samples were incubated in sealed tubes and quenched on ice before the colorimetric readout (Table 1).
+<!-- EDITORIAL-ANNOTATION:BEGIN id=E03 target=SYNTH-P004 -->
+
+> **Editorial annotation E03 (target SYNTH-P004, scientific_condition) — not part of the original publication**
+>
+> The Table 1 readout conditions should be read together with the source's unresolved discrepancy: earlier reports describe a 45 °C half-life of 12 min, whereas these data imply a longer half-life at 40 °C, which the source attributes to different buffer compositions. This note is marked uncertain because the supplied material does not settle this conflict.
+>
+> - Evidence 1: `SRC:source/paper.txt#S0001` — "Samples were quenched on ice before the colorimetric readout"
+> - Evidence 2: `SRC:source/paper.txt#S0002` — "Earlier reports [1] describe a 45 °C half-life of 12 min, whereas the present data imply a longer half-life at 40 °C; the discrepancy remains unresolved because buffer composition differs between studies"
+> - Certainty: uncertain — Buffer composition is not specified in the supplied material, so the source conflict cannot be resolved here.
+> - Unresolved: Conflict between the earlier reported 45 °C half-life and the present 40 °C data remains unresolved.
+> - Cross-checked: MS:working_chapters-B0003, SRC:source/paper.txt#S0002 — Compared the Table 1 readout described in section 2 with the target results paragraph and the source conflict paragraph.
+
+<!-- EDITORIAL-ANNOTATION:END id=E03 -->
 
 | Condition | Time (min) | Residual activity (%) |
@@ -34,2 +60,14 @@
 <!-- SYNTH-P007 -->
 We did not test temperatures above 50 °C, so the upper stability boundary remains unresolved.
+<!-- EDITORIAL-ANNOTATION:BEGIN id=E04 target=SYNTH-P007 -->
+
+> **Editorial annotation E04 (target SYNTH-P007, limitation) — not part of the original publication**
+>
+> This limitation is consistent with the source, which states that temperatures above 50 °C were not tested, so the upper stability boundary is not established by these data. The original paragraph is preserved; the annotation only records the source boundary and does not extrapolate stability beyond the tested range.
+>
+> - Evidence 1: `SRC:source/paper.txt#S0002` — "temperatures above 50 °C were not tested, so the upper stability boundary is not established by these data"
+> - Certainty: supported
+> - Unresolved: none
+> - Cross-checked: SRC:source/paper.txt#S0002, MS:working_chapters-B0006 — Compared the stated limitation with the tested conditions recorded in section 2 and the source limitations paragraph.
+
+<!-- EDITORIAL-ANNOTATION:END id=E04 -->
```
