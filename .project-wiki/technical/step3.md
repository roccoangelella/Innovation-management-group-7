---
id: TECH-STEP3
type: technical
status: active
title: Step 3 present value extraction and scoring
created: '2026-11-30'
updated: '2026-12-04'
tags: []
related: [TECH-CODEBASE-MAP, TECH-TESTING]
source_paths: [41_extract_present_value.ipynb, src/step3_extract.py, src/step3_score.py, src/step3_supplement.py, src/step3_review_extract.py, src/step3_dated.py, src/step3_source_audit.py, src/step3_source_sensitivity.py, src/step3_final.py, tests/test_step3.py, tests/test_step3_final.py, requirements-step3.txt]
confidence: confirmed
---

# Step 3 runbook

Open the root notebook `41_extract_present_value.ipynb` in the cloned TIP workspace. Use the existing tracked `data/final/humanoid_patents_final.csv` (7,102 provisional model-positive IDs). Set EDITION and LAST_COMPLETE_YEAR to the actual release and last complete observation year. Run all cells using the TIP kernel. Download `data/step3_local.zip` privately. The directory and ZIP are ignored by Git. Do not commit PATSTAT bulk extracts. If extraction fails, keep the partial directory and use a fresh OUTPUT path (under data/step3_local*) for a retry.

CLI alternative from the root:

    python src/step3_extract.py --edition ACTUAL_RELEASE --last-year YYYY

Detailed citation extraction is enabled; legal events optional (--legal). For core-only retry use --no-details. SQL iterator follows Step 1 code, exports explicit headers even when empty, records row counts, hashes, source, release and cutoff; manifest written after all queries succeed. No citing-family sector restriction.

Offline prototype:

    python src/step3_score.py data/step3_local outputs/step3_preview
    python -m unittest discover -s tests -p test_step3.py -v

Requires pandas/numpy. Initial configurable cohort 2014–2020, five-year citation horizon and grant-age cutoff, 10 families minimum, up to 20 firms, 80% family-level coverage gate. Full-counting applicants identified via PSN sector; optional JSON alias map. Sector-relative fractional CPC cohort means, raw global and EP mature grant rates, mean office breadth, quadrilateral share. RRF and mean-ratio sensitivity with tutorial weights (40/15/20/25), equal weights and leave-one-out. These are preliminary design choices, not validated rankings. Grant flags are snapshot status, not historical grant dates. Priority is minimum of available filing and explicit priority claims, not verified recursive priority. Unknown dates and zero citations are distinguished where possible. No global CPC reference extraction, office-adjusted grants, bootstrapping, self-citation exclusion by owner, X/I score or final shared firm IDs yet. No actual PROD execution or final scores verified. Offline tests authored, execution pending. Reconcile 7,102 vs teammate-cleaned 7,096 and company mappings before definitive scoring.

## 2026-11-30 — observed PROD export audit

User-uploaded step3_local.zip: declared 2026 Autumn / PROD / observation cutoff 2025; source hash de06e29a8c9053a80183ee3ed2e739d6e552892c528f8b93cb348adc70fc6132 matches committed corpus. All ten CSV hashes and row counts independently verified. 7,671 unique PI applications across 5,767/7,102 families; 1,335 not represented. Applicants cover 5,752 families and CPC covers 4,334. Forward pairs 33,434 unique, 20,587 distinct citing families with valid publication years, 4,236 cited sector families (625 lack PI application records in export). Detailed citations 45,243 and categories 22,901. No optional legal events.

Local earlier scoring prototype ran on actual upload (2014–2020, five-year citation/grant thresholds, min 10 families, 80% coverage). 1,740 in-window observed families, 1,550 with mature citation counts, 1,368 with CPC-adjusted influence. 506 corporate PSN names with 9 meeting minimum size; 5 pass all coverage gates. Multiple historical SoftBank/Aldebaran name variants among five; UBTECH has only 62.5% eligible influence coverage and Boston Dynamics 78.6%. This is NOT a valid corporate ranking; no final results published. Scope loss may be due to non-PI records, edition drift or another source issue; original CPC SQL also filters PI, so do not assume utility models explain missing records.

Run from TIP root after pull: `python src/step3_supplement.py`. Export all IPR types/counts for the input family IDs and IPC classes for PI applications. Upload `data/step3_local_supplement.zip` privately. Existing export preserved, supplemental live query untested. Use IPC-based cohort normalization as separate sensitivity or consistent baseline only after evaluating coverage (not silently mixing IPC/CPC). Reconcile company aliases and window with Step 2/4 teams before final scores.

## 2026-12-01 — actual supplementary export and mature-portfolio ranking

Both supplementary CSV hashes and row counts match the original-linked manifest. All 5,767 PI families were already represented in the original extraction. Of 1,335 excluded IDs, 1,324 have UM only, five DP only and six are unmatched. IPC covers 5,763 PI families (99.93%) versus CPC 4,334 (75.15%). Primary normalization uses IPC throughout; CPC is sensitivity. Original ZIP SHA256 b15614fb1925291cc2998d5ef5f391b2dc27b9a182b400336322f88305f8f833; supplement ed43c4ce998cce4c943f13475568593440108d93004ced3450118eff07f417c2. Both remain private.

Reproduce from repository root with the private ZIPs:

    python -m pip install -r requirements-step3.txt
    python src/step3_final.py data/step3_local.zip data/step3_local_supplement.zip outputs/step3_final
    python -m unittest discover -s tests -p test_step3_final.py -v

Baseline is 2010–2020 earliest available priority/filing years, first publication through 2020, five-year citation horizon through 2025, PI only. Grant snapshot in 2026 restricted to filings through 2020 (not historical as-of 2025), exclude WO and kind T for grant/office measures. 1,890 mature families. Full count by unique applicant-family; PSN company sector plus normalized names, explicit aliases and unique HAN matches for UNKNOWN. Aldebaran/SoftBank Robotics Europe is a historical lineage, not current SoftBank ownership (https://www.softbankrobotics.com/news/20160519a/; https://www.softbankrobotics.com/news/20220412a/). Current assignees and group structures remain unverified. Keep applicant lineage labels, not ownership claims. Sector-selected relevance remains provisional.

Fractional IPC subclass × year means, minimum 10 cohort families before year-only fallback. Influence five-year family pairs; corporate self-citations retained. Success global mature grant rate; volume sector family share; globalization distinct offices. Equal 25% weights and RRF; 20 largest eligible applicant lineages (minimum five mature families, 80% family-level coverage; 22 eligible), 11 at ten-family gate. First four ranks unchanged at stricter gate: Boston Dynamics 88.19, Samsung Electronics 84.97, Aldebaran 84.74, UBTECH 84.13 (20-firm scores). Fixed-shortlist rank correlations: tutorial weights .950; mean .941; office-adjusted grants .970; company-fractional volume .973; minimum across alternatives .879. CPC comparison .965 on 14 common firms; recent three-year comparison .782 on 16. 496 of 500 conditional family resamples valid, rank 5th–95th percentiles Boston Dynamics 1–6, Samsung 1–5, Aldebaran 1–5, UBTECH 1.75–7. Not statistical confidence intervals for patent universe; cohort means and shortlist held fixed.

Four local synthetic tests passed on analysis source (aggregation, aliases, checksum, maturity); actual 20 IDs unique, scores bounded. Generated private CSVs for scores, indicators, alternative scenarios, annual shares, recent portfolios, categorized X/I prior-art shares (only pairs with observed categories, not legal blocking proof), bootstrap intervals and figures. No raw metadata committed. Scoring results are a working mature portfolio analysis, not a financial or current-assignee valuation; shared Step 2/4 company IDs, current ownership and relevance reconciliation remain open. No further TIP query required for this baseline.

## 2026-12-01 — independent adversarial review: release blocked

External reviewer verdict FAIL for definitive current-firm ranking and Magic Quadrant integration; all 17 frozen CSVs reproduced with no differences over 38,785 compared non-key cells. Independent calculation also agrees. Review archive remains private. Findings C01/C02 (current owner/viability, corpus relevance and source provenance), H01–H08 (translation padding, dated citations, missing citation paths, mature-cohort selection, grants, entity aliases, aggregation, conditional bootstrap), M01–M06 and L01. Original evidence retained at commit 99db48eb1397503342c0863118e82fdad4a0b0ac. H01 confirmed 132 padded T records, 31 mature, affecting 20 mature families, no baseline RRF rank change. Dated publication proxy changes 242 counts and 11,206 to 10,575 aggregate citations; not a definitive replacement. Reviewer reports Aldebaran liquidation and Hyundai/Boston Dynamics related ownership; independent current-title registry verification remains open.

New `src/step3_review_extract.py` verifies exact pinned source bytes and ID set against original manifest, then extracts application business keys, publication and first-grant dates, both citation paths separately (publication and application), priority dates and independent counts. No current legal title inferred. Run from TIP root:
    python src/step3_review_extract.py
Upload `data/step3_local_review.zip` privately. Edition is inherited declaration, not independently authenticated. If original ZIP absent but directory exists, use --original data/step3_local. SQL not live-tested. Existing output untouched.

Applied code corrections to original historical benchmark: trim authority/kind, exclude unknown kinds, retain undated citation links, reject invalid chronology, deduplicate owner links, reject invalid weights/method/nonfinite inputs, reject empty manifest and mismatched checksum/rows explicitly, handle combined X/I codes and blank categories. These edits are not a validated current-company release; remaining provenance, dated citation, current entity and robustness work requires evidence and fresh tests. Do not treat earlier results as approved for submission.

2026-12-01 repair verification: all 53 review-archive listed checksums matched; the repaired scoring module was executed locally on both real inputs, Git blob e017afc51ad8a23361a4cc2d76047964e5b948c4 matches repository. All 20 baseline scores and ranks unchanged. Four added regression tests and four local original tests (checksum exception updated) passed; not a full closure of adversarial issues. Independent corporate evidence: Hyundai confirmed controlling acquisition on 2021-06-21 (https://www.hyundai.com/content/hyundai/worldwide/en/newsroom/detail/0000000516.html), and was pursuing remaining SoftBank stake on 2026-07-16 (https://www.hyundai.com/worldwide/en/newsroom/detail/0000001225.html); no completed full acquisition claimed. French registry publication reports Aldebaran judicial liquidation judgment 2025-06-02 (https://www.pappers.fr/entreprise/aldebaran-483185807). Current patent title not established. Dated TIP query and definitive ranking still pending.

## 2026-12-01 — dated export received and historical benchmark revised

New user export SHA256 4cfe204d1078f618902f6125014203e4a7f73246556f10dbb473f145473ef2a3. All nine manifest CSV hashes and row counts verified. The export reports exact pinned source hash and ID-set check, linked to original manifest. All 7,671 PI application IDs match; 9,039 all-type applications, zero duplicate trimmed application business keys, independent family/IPR counts agree. 12,737 publication rows; 5,114 first-grant flags. All 33,434 family citation pairs reconcile with TLS212 union of publication and application paths, nine pairs application-only; no unknown dated citing-publication records. Edition remains user-declared. Source export query_origin blank for all IDs because actual builder field is source_query. Source relevance, six unmatched IDs and cross-step scope remain open. No current legal title verification.

Local dated historical benchmark (script `src/step3_dated.py`) uses first PI publication plus five calendar years inclusive; citing publication date is observation proxy, not search-report date. Cutoff 2025-12-31; only kind-A national/regional applications published and filed by cutoff; first grant publication by cutoff, three unknown eligible grant outcomes. Same 1,890 families and 20 lineages. 9,806 distinct within-window pair counts vs 11,206 in frozen year benchmark, 517 changed family counts. Grants 1,436/2,475 known among 2,478 eligible applications, versus frozen 1,469/2,510 before multiple fixes. Top 4 unchanged; 15/16 swap. Office-adjusted UBTECH first, equal-weight mean Aldebaran first; hypothetical Hyundai/Boston Dynamics union and Aldebaran exclusion first under RRF (scenario, not title assertion). Recent 3-year scenario 2,141 families, 19 lineages, 16 common, rho .768. Include all observed names in recent audit, not only PSN company labels; e.g., Figure AI and Zhuji Power appear as UNKNOWN. Historic hashed lineage IDs not shared corporate identifiers. Four local checks passed (date, ranks, archive rejection, output invariants). No final current-company scores. The local package includes comparison and chart; bootstraps must be reissued on final source and group mapping. No bulk extracts committed.

Reproduce dated analysis from root:
    python src/step3_dated.py data/step3_local.zip data/step3_local_supplement.zip data/step3_local_review.zip outputs/step3_dated

Next user action (no new TIP query):
    python src/step3_source_audit.py
Upload data/step3_local_source_audit.zip privately. Source audit helper uses git show at pinned commit and verifies hash, origins and exact review IDs, includes source CSV and per-origin scope reconciliation. It has not been run on the pinned source in this environment. Remaining independent review gate: relevance and current entity registry, common Step 2/4 universe, fresh audit. Keep release status HISTORICAL_ONLY. No missing score to zero.

## 2026-12-01 — pinned source received; selection and bootstrap remediation

Source-audit ZIP SHA256 b692ef03f5ce748bd3d2988cb7ca90c17076e7bd33bff83295606bb5e51fcfef. Independently verified pinned CSV SHA256, exact source IDs, query origins and IPR types against corrective review counts. Original CPC 3,110 PI plus 6 unmatched; novel V3 2,657 PI, 1,324 UM, 5 DP. All 7,102 unique IDs nonblank English abstracts, model decision 1, score >=0.5. Six unmatched remain unresolved. Source provenance component of C02 now closed for observed data; relevance still open. Fixed future source_id export's query_origin mapping to actual source_query; no need to re-export.

Executed dated historical benchmark again from three archives, reconstructed all four indicators on 1,890 families and 20 lineages with exact same applicant mapping; all agree within rtol 1e-10/atol 1e-12. Additional script `src/step3_source_sensitivity.py`: for source and score subsets recomputes IPC/year means, sector denominator, eligibility and RRF with c=20, fixed baseline candidate list. Original CPC only: 1,268 families, 14 eligible, rho .925, Boston Dynamics first; V3 only 622, 6, rho .943, UBTECH first. Score >=.7: 1,448, 19, .933, Disney; >=.8: 1,233, 15, .771, UBTECH; >=.9: 923, 11, .909, Samsung; >=.95: 634, 4, .200, Union Brother. Correlations common eligible names only. Model scores are not calibrated relevance probabilities. Retain baseline threshold pending adjudication.

1,000 seeded multinomial family draws, joint ownership links preserved, IPC/year means refitted each draw. 994 computable draws, only 173 satisfy all original eligibility gates simultaneously. Fixed candidate universe, historical mapping and observed corpus; not population CIs. Empirical 5th–95th rank bounds 1–6 for four historical leaders; top-three frequencies Boston Dynamics 67.0%, Samsung 62.4%, Aldebaran 65.4%, UBTECH 45.3%. Relevance and group/title uncertainty remain outside bootstrap. Script generates blinded 100 sample (25 per query origin × mature membership, seed 1212026, stratum sizes V3 nonmature 2,035 / mature 622; CPC nonmature 1,842 / mature 1,268). Keep private mapping key separate from blinded reviewer; independent labels pending. Retained-only sample cannot estimate recall. Two diagnostic examples, passive toy and wearable exoskeleton, are scope concerns, not a population precision estimate.

Targeted entity evidence: French parliamentary answer confirms Aldebaran judicial liquidation 2025-06-02 (https://questions.assemblee-nationale.fr/q17/17-5089QE.htm); Maxvision reports purchase of core assets including key NAO/Pepper IP 2025-07-10 (https://en.maxvision.com.cn/about/news/66987745943500916). Do not attribute all 26 mature patents to Maxvision. Hyundai controlling stake verified in 2021; pursuit of remaining stake reported in July 2026, not completion. ATR official profile is a stock company dedicated to advanced basic research (https://www.atr.jp/about/ir/index_e.html); JITRI umbrella describes applied research/investment (https://www.jitri.cn/en/about), exact named subentity not verified. Working 20-name registry marks current patent title unverified for all. No current company scores released.

Reproduce from root (four ZIPs in data/, prior dated output in outputs/step3_dated):
    python src/step3_source_sensitivity.py data outputs/step3_dated outputs/step3_source_sensitivity --draws 1000

No additional TIP query. Private results and sample not committed. All source and results outputs remain historical-only. Remaining release gates: independent relevance labels and near-sector recall evidence, six unmatched source families, shared Step 2/4 company IDs/roster, verified current title and operating status for strategic candidates, fresh independent review.

## 2026-12-04 — first blinded relevance assessment received

Private reviewer ZIP SHA256 de0ff7ad5801c23d354ffbb3d265a5a761950a6b728ad90d4ba85b114153f450; blind CSV SHA256 a010351be4eae37860d03c918ddb9f0d11e668ca10d939cfab522bd635bae5a0. Verified 100 unique IDs, all 100 verbatim quotes, all 100 source abstracts exact and source group/model scores concordant with pinned corpus. Reviewer reports individual semantic reading; cannot establish this from file integrity alone. AI-assisted, not human-adjudicated.

| Origin | Mature | Population | Sample | CORE | ADJACENT | OUT_OF_SCOPE | UNCERTAIN |
|---|---|---:|---:|---:|---:|---:|---:|
| Original CPC | yes | 1268 | 25 | 11 | 12 | 2 | 0 |
| Original CPC | no | 1842 | 25 | 18 | 4 | 3 | 0 |
| Novel V3 | yes | 622 | 25 | 17 | 4 | 4 | 0 |
| Novel V3 | no | 2035 | 25 | 22 | 1 | 1 | 1 |

Total 68 CORE / 21 ADJACENT / 10 OUT_OF_SCOPE / 1 UNCERTAIN. Stratified estimate p=sum_h W_h p_h, W_h=N_h/N. Estimated variance=sum_h W_h^2*(1-n_h/N_h)*p_h*(1-p_h)/(n_h-1). Approximate normal 95% sampling intervals clipped to [0,1], not exact for small/zero cells; exclude reviewer disagreement/systematic error. Over all 5767 PI: CORE 71.06% (62.35–79.77); ADJACENT 18.80% (11.69–25.91); OUT_OF_SCOPE 8.73% (3.02–14.43); UNCERTAIN 1.41% (0–4.16); CORE+ADJACENT 89.86% (83.58–96.14). Mature population 1890: CORE 51.90% (37.40–66.40), broad 89.37% (80.74–97.99); other 3877: CORE 80.40% (69.54–91.25). Core difference 28.50 percentage points. Original CPC all PI CORE 60.58%, novel V3 83.32%. First reviewer is not a calibrated gold standard; retained-only review cannot estimate recall.

Decision: keep historical benchmark as exploratory broad technology strength, not definitive core-sector score. No sample-based individual label imputation. Prepared private extended blinded audit (SHA256 ea37207e9c4997ae314a9b0f8774bd800be520faf268489840030bcf58304403): original 100 anonymous rows for independent repeat review (50 mature and 50 other) and remaining 1840 mature families in 19 randomized batches, generated by pandas sample(frac=1, random_state=20261204) over pinned source-order mature IDs not in original sample. Total 1940 unique abstracts; exhaustive coverage of 1890 mature IDs. Private crosswalk and first labels withheld. No further TIP queries for this audit. Repeat classification, full mature labels and adjudication pending. Recompute both CORE-only and CORE+ADJACENT benchmarks with refitted cohorts when labels are available. Current entity title and shared universe remain unresolved. Historical-only release gate continues.

## 2026-12-04 — extended audit partial return and repeat agreement

Received private extended_relevance_results.zip SHA256 d0d68e5eeed6efa65714a35d8b25c0792596f35130de999d83772731bfa4574a. Reviewer reports execution-budget limit; only batches 00 and 01 (200/1940 unique abstracts) delivered. Verified exact IDs and verbatim quotations for both batches. Repeat 100: 91 exact agreements, Cohen kappa .8089577584; binary CORE agreement 93%, kappa .8350612630; CORE+ADJACENT agreement 98%, kappa .8978549540. Second reviewer 71 CORE, 18 ADJACENT, 8 OUT_OF_SCOPE, 3 UNCERTAIN. Nine four-class disagreements, seven among mature families; no claim that either reviewer establishes gold truth. Second review's design-weighted CORE share 73.61% overall and 64.00% mature, compared to first 71.06% and 51.90%; review-specific differences remain material despite high overall agreement. Batch 01 counts 60/25/14/1. Extended labels now cover 150/1890 mature families; 1740 remain. Across the 150 mature extended labels: 92 CORE, 37 ADJACENT, 19 OUT_OF_SCOPE, 2 UNCERTAIN (descriptive incomplete counts, not a population estimate). 

Operational response: private outer archive step3_remaining_review_batches.zip SHA256 0b98b46800e9473f2c8076c9978a10d72d88dee1209753769293c5e93ef9f168 contains 18 individual batch ZIPs (02–18 each 100, 19 has 40), same original rubric and a shortened one-batch instruction. Separate blind follow-up of nine repeat disagreements (no earlier judgments supplied). No duplicate review of completed batches necessary. Require independent labels and reconcile disagreements before final core and broad reruns. Full mature census and current company mapping still pending; no definitive ranking, no new TIP queries. Individual data remain private.
