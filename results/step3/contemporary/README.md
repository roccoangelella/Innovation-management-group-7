# Step 3 — contemporary scoring, 15 December 2026

**Release scope:** provisional model-positive PI applicant lineages, published by 2025-12-31; not current patent title or acquisition availability. The independently reviewed historical CORE/extended release is retained unchanged. The regenerated extracts reproduce the original 7,102-family corpus, but do not recover its private manual/AI relevance ledger.

## Results
4,475 published families with earliest priority 2010–2025; 71 scored lineages (22 four-indicator, 49 low-evidence); 46 shortlisted, 45 handoff candidates after excluding historical-only Aldebaran. The roster includes all eligible observed companies with at least five families and predeclared watchlist brands with at least one family. Three sparse watchlist portfolios are flagged. 24 scored lineages have legal-form-only identity evidence, not verified legal status. Union Brother has 11 families and nine overlap UBTECH; exclude the standalone applicant, not sector families. No group-wide inheritance or addition of scores. Kepler Exploration is mapped to Kepler Robot (CN118906050A applicant information change). Shenzhen Youshijie is grouped with the UBTECH applicant lineage (CN107953360A and UBTECH corporate disclosures). Figure Al is a variant in an observed Figure AI family. Two Fourier Power Beijing families, 87674064 and 87620627, are assigned to Fourier's analytic lineage on family-specific transfer evidence CN116605329A and CN116619361B, not a blanket company merger. Additional non-verified corporate relationships remain separate.

## Method
- Volume: unique firm-family links / all 4,475 reference families; full counting for co-applicants.
- Influence: one-year fixed citation exposure from first publication; fractional IPC subclass/year means, year fallback for fewer than 10 families; require at least five observed families and 80% coverage in eligible cohort.
- Success: proportion of known grant outcomes among national/regional kind-A applications filed at least five years before cutoff, with at least five families and 80% known application outcomes.
- Globalization: distinct non-WO offices within three years after first publication, including only families with full exposure; at least five families and 80% coverage.
- Each observed indicator becomes an average-tie percentile across firms with an observed value, on 0–100 scale. Score = equal-weight mean of four percentiles with 50 for a single missing indicator, only when at least three indicators are observed; lower/upper replace missing with 0/100. Firms with fewer than three indicators have blank score and rank. These are conditional identification bounds, not confidence intervals. Midpoint rank is assumption-sensitive; do not infer missing quality is average or rank low-evidence firms definitively. Historical RRF scores are not on the same scale.

## Reproduce
From repository root, privately restore the three ZIPs (or run `python src/step3_regenerate.py --edition "2026 Autumn" --last-year 2025` in authenticated TIP, using the actual edition). Then:
```bash
pip install -r requirements-step3.txt
python src/step3_present_value.py data/step3_local.zip data/step3_local_supplement.zip data/step3_local_review.zip outputs/step3_remediated
python -m unittest discover -s tests -p test_step3_present_value.py -v
```
The script exports the full corporate mapping (1,632 distinct PSN/HAN/sector/country records), full scores, shortlist, compact release table, handoff and private audit tables. This folder contains the exact compact release_scores.csv as present_scores.csv and quadrant_candidates.csv. The published applicant_mapping.csv is the normalized PSN-only crosswalk for scored lineages and Union Brother, derived from scored_applicant_mapping.csv (97 distinct rows; normalize PSN using norm(), deduplicate four fields name, firm, included, roster_excluded and sort by firm/name). The full mapping remains in generated outputs; family-specific Fourier assignment and country safeguards in code supersede the compact crosswalk.

All 21 export tables verified against manifest checksums and row counts. Two final runs yielded seven byte-identical output files; nine actual-data checks and two synthetic unit tests passed. No independent review of revised model. The user-reported 2023–25 counts are broader filing counts, not necessarily comparable to published-by-cutoff PI-only counts (Fourier 94, LimX 52, Ligong 49 in this analysis). No proof of exact population coverage.

## Step 4/5
Use lineage_id, not ad hoc spelling, to join future scores. Candidate list has no imputed future scores; quadrant_ready remains False pending a unique-key join and shared roster approval. Mark low evidence and plot score bounds, not a definitive classification. Historical-only Aldebaran remains in the score table, not the current handoff. Current legal title, group-level completeness and operation/target status are not established. The prior reviewed CORE and extended tables have only a fixed-roster exclusion sensitivity at c=20; reclassification-specific re-estimation requires the missing original review ledger. No final independent sign-off claimed.

## Evidence
- Course kickoff, pp. 9, 13–15, 18; Hall, Jaffe & Trajtenberg (2001), doi:10.3386/w8498; Squicciarini et al. (2013), doi:10.1787/5k4522wkw1r8-en.
- https://patents.google.com/patent/CN118906050A/en
- https://patents.google.com/patent/CN107953360A/en
- https://www1.hkexnews.hk/listedco/listconews/sehk/2023/1229/sehk23120100030.pdf
- https://patents.google.com/patent/CN116605329A/zh
- https://patents.google.com/patent/CN116619361B/zh
- https://www.limxdynamics.com/zh/about and https://www.szrie.com/ExhibitorView-6802

## Shared delivery — 15 December 2026
The [Step3_Files Drive folder](https://drive.google.com/drive/folders/1Rc9Q917Q4WZAxNMgGndnbpJ76xVtc8nY) now contains the [revised PDF](https://drive.google.com/file/d/1NfXDr9ldxZyo2WL4flzSHo_j6n-t2CQu/view), [complete contemporary release ZIP](https://drive.google.com/file/d/1rbcjDiNfD11csLr5DEgWz635_zgazKO3/view), single active scoring script and [individual outputs](https://drive.google.com/drive/folders/14XXloQYSHqAB5Q8w2aaON5KT9Baw10Up), including the full corporate mapping (academic-team use), historical Union exclusion sensitivities, validation and missing-evidence sensitivity. The existing Drive guide, source traceability, experiment register and inventory are updated; historical content and the byte-identical frozen reviewed ZIP are preserved. Public Git includes the compact crosswalk, `missing_evidence_sensitivity.csv` and `validation.json`. Restricted raw PATSTAT archives and the missing private relevance ledger are not shared in the release. No claim of new scientific closure or final quadrant approval.

## 16 December evidence eligibility correction
25 of 71 lineages are rankable (22 complete, 3 provisional); 22 of 45 handoff candidates are rankable (21 complete, 1 provisional). Retain all candidates and bounds; do not definitively classify intervals crossing the present threshold. Ranks use the full eligible roster. Prior ZIP/PDF and validation artifacts describe the earlier release and are superseded for ranking. Compact CSVs were recalculated from existing published scores; raw TIP rerun and Python tests remain pending.
