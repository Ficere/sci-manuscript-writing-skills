# Change map — baseline → revised manuscript

- Baseline: `baseline.md` (sha256 6b9be47cf3a907ba, 11 paragraphs)
- Revised:  `revised_manuscript.md` (sha256 065130fb5483a6ac, 14 paragraphs)
- Edits: 9 applied / 0 failed · anchors verified: 9/9

| id | op | comments | baseline location | revised location | before → after | reason |
|---|---|---|---|---|---|---|
| E09 | replace | C5 | P001 · abstract · L5–5 | P001 · abstract · L5–5 | Here we show that anti-IL-6 treatment increased IFN-γ+ CD8+  → In this single-arm, open-label study, we show that anti-IL-6 | State the study design explicitly in the Abstract. |
| E01 | replace | C1 | P001 · abstract · L5–5 | P001 · abstract · L5–5 | We conclude that IL-6 blockade reverses T-cell exhaustion. → We conclude that IL-6 blockade is associated with improved C | Temper the causal conclusion in the Abstract and state the small-cohort limitati |
| E07 | insert_after_paragraph | C4 | P002 · introduction · L9–9 | P003 · introduction · L11–11 |  → Prior work on IL-6 signaling and checkpoint blockade resista | Cite prior work on IL-6 and checkpoint blockade and state how the present study  |
| E04 | replace | C2 | P005 · methods · L23–23 | P006 · methods · L25–25 | Two-sided t tests were used; p < 0.05 was considered signifi → Two-sided Welch t tests were used for all between-group comp | Specify the test, state explicitly that no multiple-comparison correction was ap |
| E06 | insert_after_section | C3 | P006 · methods · L27–27 | P008 · ethics · L33–33 |  → ## Ethics statement The study protocol was approved by the i | Add the missing ethics statement covering human and animal work; approval number |
| E02 | replace | C1 | P007 · results · L31–31 | P009 · results · L38–38 | These results demonstrate that IL-6 blockade reverses exhaus → These results show that IL-6 blockade is associated with red | Replace causal wording in Results with association language. |
| E03 | replace | C1 | P008 · discussion · L35–35 | P010 · discussion · L42–42 | Our findings demonstrate that IL-6 blockade reverses T-cell  → Our findings suggest that IL-6 blockade may improve CD8+ T-c | Temper Discussion claims, remove cure claim, add an explicit small-cohort limita |
| E05 | replace | C2 | P009 · data_availability · L39–39 | P011 · data_availability · L46–46 | Data are available on reasonable request. → Data and analysis code will be deposited in a public reposit | Replace on-request statement with a public-deposit commitment; repository ID sti |
| E08 | insert_after_section | C4 | P011 · references · L45–45 | P014 · references · L54–54 |  → [3] Clinical Cancer Research (2020) study on IL-6 signaling  | Add the new reference entry [3] corresponding to the citation inserted in the In |

## Paragraph-level diff blocks

- replace: base P001 → revised P001 · IL-6 signaling promotes CD8+ T-cell exhaustion in solid tumors. In this single-arm, open-label study
- insert: base - → revised P003 · Prior work on IL-6 signaling and checkpoint blockade resistance has been reported [3]; here we exten
- replace: base P005 → revised P006 · Two-sided Welch t tests were used for all between-group comparisons; p < 0.05 was considered signifi
- replace: base P007, P008, P009 → revised P008, P009, P010, P011 · The study protocol was approved by the institutional review board (approval number to be confirmed b
- insert: base - → revised P014 · [3] Clinical Cancer Research (2020) study on IL-6 signaling and checkpoint blockade (full citation d
