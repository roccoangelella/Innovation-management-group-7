---
id: TECH-STEP0
type: technical
status: active
title: Step 0 academic scripts
created: '2026-12-13'
updated: '2026-12-13'
tags: []
related: [TECH-ARCHITECTURE, TECH-TESTING]
source_paths: [src/step0_extract.py, src/step0_clean_filter.py]
confidence: confirmed
---

# Step 0: two-file academic implementation

Two functional scripts are an additional submission-oriented interface; legacy implementations and historical artifacts remain unchanged. No new TIP, API or GPU run was executed. This is not a verified end-to-end replacement.

## Run order

Run from the repository root; choose distinct output paths to avoid overwriting frozen datasets. Use pandas and scikit-learn for offline stages. TIP requires its epo.tipdata package; fresh GPU filtering requires Python 3.12+, two T4s, Hugging Face access, the pinned native checkpoint's requirements installed in advance, and removal of incompatible optional torchaudio as documented in the historical Kaggle runbook. Translation requires LLM_ENDPOINT and GEMR_API_KEY environment variables.

```bash
# TIP — original query (add --novel-sql with the original V3 SQL when recovered)
python src/step0_extract.py --stage collect --original outputs/step0/original.zip

# Translate each cohort; historical completed translation normalized abstract to English
python src/step0_clean_filter.py --stage translate --input outputs/step0/original.zip --output outputs/step0/original_en.csv --normalize-abstract
# Kaggle — run once per cohort, or reuse archived predictions
python src/step0_clean_filter.py --stage filter --input outputs/step0/original_en.csv --output outputs/step0/original_predictions.csv
python src/step0_clean_filter.py --stage retain --input outputs/step0/original_en.csv --other outputs/step0/original_predictions.csv --output outputs/step0/original_positive.csv

# Replay merge from historical positive archives (second archive must be recovered)
python src/step0_clean_filter.py --stage merge --input data/filtered/filtered_patents.zip --other novel_filtered_patents.zip --output outputs/step0/merged.csv

# TIP — supply teammate historical enrichment SQL template, with FAMILY_IDS token
python src/step0_extract.py --stage enrich --retained outputs/step0/merged.csv --enrichment-sql historical_enrichment.sql --output outputs/step0/enriched.csv
python src/step0_clean_filter.py --stage clean --input outputs/step0/enriched.csv --output outputs/step0/clean.csv

# Reproduce benchmark from archived scores and existing annotations
python src/step0_clean_filter.py --stage evaluate --input holdout_predictions.csv --other samples/humanoid_semantic_holdout_100/semantic_holdout_100_labeled.csv --output outputs/step0/metrics.json
# Summarize existing Masali labels standardized to sampling_frame and label
python src/step0_clean_filter.py --stage validate --input query_validation_labels.csv --output outputs/step0/query_validation.csv
```

## Boundaries

Original 64-CPC SQL, translation and classification prompts, model revision, FP16 patch, hash sharding and teammate cleaning rules are taken from the versioned source. Fresh model/API runs can differ from historical outputs; use frozen artifacts for exact comparison. Simplified translation and inference deliberately omit retries/checkpoints/monitoring. Use the original resumable scripts for long-running production if necessary.

The exact V3 keyword SQL, exact teammate enrichment SQL, enriched/cleaned reference files, and completed Masali annotations are not available in the inspected repository. The extraction script accepts external SQL rather than fabricating query logic. The query validation function summarizes supplied annotations, not the historical sampling/annotation pipeline in full. Existing challenge sets remain frozen inputs. The original source documents filing year, not verified earliest priority year. No independent human labels, global recall or newly verified dataset equivalence are claimed. Reference counts remain 261,357 candidates, 259,975 nonempty abstracts, 7,102 model positives and 7,096 separately cleaned families.

See [historical cleaning audit](../analysis/patstat-cleaning-validation-2026-11-23.md) and [data provenance](../../data/README.md).
