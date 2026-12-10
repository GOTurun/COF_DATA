# Alias decision case

Row 1096: TFPB-NBPDA COF nanocrystals -> 10.1021/jacs.7b07457
Printed product label: TFPB-PDA COF nanocrystals
Cache: 10.1021_jacs.7b07457__SI__mu.txt; quote length: 291
Literal DB name in quote: False
Recipe numbers: 8/8 (cell/PXRD excluded)
Identity: {"doi_mark": true, "title_mark": false, "detail": "acs-manuscript-id-watermark: s18 s20 s22 s32 downloaded from pubs.​acs.​org/​jacsat/​article-supplement/​1236170/​pdf/​ja7b07457_si_001/​ by hong kong polytechnic univ user on 28 october 2026 s2 section s1 met | title-unusable"}

> The synthesis of TFPB-PDA COF nanocrystals is carried out at the same condition as COF-366, where 5 mg TFPB, 5 mg NBPDA, and 15 mg PVP (Mw. = 360,000) were dissolved in 0.3 mL toluene, 0.7 mL ethanol, 60 µl TFA and 10 µl water and heated under microwave irradiation at 120° C for 30 minutes.

## Collisions across the entire current DB
Numeric full matches (>=4 values): 1
Also carrying both ligand tokens in their stored names: [1096]

| Row | Material | Values | Both ligand tokens |
|---|---|---|---|
| 1096 | TFPB-NBPDA COF nanocrystals | 8 | True |

## Literal-name controls (cell/PXRD excluded)
Numeric matcher results are not chemical equivalence or permission to repair text.
Row 613: quote 2/6; default document 6/6; verbatim=True
Unmatched in quote: [{"field": "ligand.amount: DPP2", "raw": "25.02 mg", "number": "25.02", "unit": "mg"}, {"field": "ligand.amount: DPP2", "raw": "0.153 mmol", "number": "0.153", "unit": "mmol"}, {"field": "ligand.amount: HHTP", "raw": "11.8 mg", "number": "11.8", "unit": "mg"}, {"field": "ligand.amount: HHTP", "raw": "0.039 mmol", "number": "0.039", "unit": "mmol"}]
Row 960: quote 5/7; default document 5/7; verbatim=True
Unmatched in quote: [{"field": "solvent: triethylamine", "raw": "100 µL", "number": "100", "unit": "ul"}, {"field": "catalyst: triethylamine", "raw": "100 µL", "number": "100", "unit": "ul"}]

## Historical concession comparison
Baseline: 407 sampled pairs; not re-measured by this case.
The earlier 47/48 exclusive keys refer only to sampled candidate pairs, not the whole DB.
The historical R0/R1 checks lowercased the needle but not the document; their pass counts are not reliable estimates of name absence.
The historical R3 grouping used a series label even for ligand-only matches; its exclusive-key count is not a ligand-pair uniqueness result.

Recommendation: allow only an explicitly approved row/DOI/printed-label mapping, after an independent chemical review.
Do not rename the DB material, loosen the global literal-name gate, or infer chemical identity from numeric matches.
Approval must specify how to store the printed label alongside the unchanged DB label. No current write path is changed here.

verdict_alias_case: decision-required; database writes: 0
