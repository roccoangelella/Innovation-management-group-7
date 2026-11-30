---
id: TECH-STEP3
type: technical
status: active
title: Step 3 present value extraction and scoring
created: '2026-11-30'
updated: '2026-11-30'
tags: []
related: [TECH-CODEBASE-MAP, TECH-TESTING]
source_paths: [41_extract_present_value.ipynb, src/step3_extract.py, src/step3_score.py, tests/test_step3.py]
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
