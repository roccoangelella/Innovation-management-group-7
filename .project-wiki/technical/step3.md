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
