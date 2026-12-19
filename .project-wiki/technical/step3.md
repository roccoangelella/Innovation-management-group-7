---
id: TECH-STEP3
type: technical
status: active
title: Step 3 present value extraction and scoring
created: '2026-11-30'
updated: '2026-12-19'
tags: [step3]
related: [TECH-CODEBASE-MAP]
source_paths: [src/step3_extract.sql, src/step3_present_value.py, results/step3/present_scores.csv, results/step3/Step3_Present_Value_Report.pdf, requirements-step3.txt]
confidence: confirmed
---

# Step 3 runbook

1. Run `src/step3_extract.sql` in EPO TIP (BigQuery Standard SQL) to retrieve one row per DOCDB family for the 7,102 unique families in `data/final/humanoid_patents_final.csv` (SHA-256 `de06e29a8c9053a80183ee3ed2e739d6e552892c528f8b93cb348adc70fc6132`). Export locally as `step3_patstat_families.csv` and keep it private in line with EPO TIP terms.
2. Install `requirements-step3.txt` (`numpy`, `pandas`, `matplotlib`) and run:

    python src/step3_present_value.py step3_patstat_families.csv \
        --cutoff 2025-12-31 --start-year 2010 --output results/step3

3. Outputs written to `results/step3/`:
   - `present_scores.csv`: 71 applicant lineages, 29 columns (`22` four-indicator, `3` provisional, `46` insufficient-evidence, `48` shortlisted, `47` active `quadrant_candidate`, keyed on `lineage_id`).
   - `Step3_Present_Value_Report.pdf`: 4-page landscape summary report.

Date filtering (`--start-year`, `--cutoff`) is applied dynamically in Python without modifying the extraction query.
