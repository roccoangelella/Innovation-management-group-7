Patent-based sector scouting for the 2026/27 Innovation Management project at Politecnico di Torino. Unit of analysis: **DOCDB patent family**.

## Datasets

| Stage | File | Families |
| --- | --- | ---: |
| TIP/PATSTAT extract | [Raw patents](data/raw/humanoid_patents.zip) | 238,824 |
| Nonempty English abstracts (original + translated) | [English corpus](data/translated/humanoid_patents_en.zip) | 237,538 |
| Original 64-CPC query: Decider Flash positives (threshold 0.5) | [Original retained patents](data/filtered/filtered_patents.zip) | 3,116 |
| Novel query: additional Decider Flash positives (threshold 0.5) | [Novel verified artifact](https://github.com/roccoangelella/Innovation-management-group-7/actions/runs/43710629726/artifacts/14162007316) | 3,986 |
| **Final deduplicated model-positive dataset** | **[humanoid_patents_final.csv](data/final/humanoid_patents_final.csv)** | **7,102** |
| Teammate-cleaned PATSTAT-enriched output (uploaded; not committed) | `humanoid_patents_clean.csv` | **7,096** |

The original raw extract contains 1,286 families without abstracts. The novel query added 22,533 distinct candidates, of which 22,437 had nonempty abstracts; 3,986 were provisionally retained. The two positive sets have no overlapping DOCDB family IDs. The final CSV has English abstracts, identifiers, original metadata, query-specific CPC fields and prediction probabilities. The full set of 237,538 screening decisions was independently checked for ID and archive integrity. **Relevance decisions are provisional, not human-validated.** See [dataset provenance, checksums, and prediction artifacts](data/README.md).

## Pipeline

1. **Collect:** [TIP/PATSTAT SQL queries](src/sql_queries.py).
2. **Translate:** [English-abstract translation](src/translate_abstracts.py) using a locally configured private endpoint (credentials must not be committed).
3. **Screen:** [Perplexity Decider Flash on two Kaggle T4 GPUs](kaggle/PRODUCTION.md), implemented in [production_run.py](kaggle/production_run.py).
4. **Clean PATSTAT enrichment:** [Teammate cleaning script](src/02_clean.py) (requires `humanoid_patents_enriched.csv`; uploaded 7,096-family result is not yet stored in the repository). See [cleaning audit and remaining query-validation checks](.project-wiki/analysis/patstat-cleaning-validation-2026-11-23.md).
5. **Validate:** [100-family evaluation runner](kaggle/run.py) and [validation methodology](.project-wiki/technical/testing.md).

To check the completed English corpus before a GPU run:

```bash
python kaggle/production_run.py --input data/translated/humanoid_patents_en.zip --expected-rows 237538 --check
```

Offline tests: `python -m unittest discover -s tests -v` and `python -m unittest discover -s kaggle/tests -v`.

## Perplexity validation — 31 October 2026

**Keyword-blind, purposively selected holdout:** 100 original-English patent families (40 provisionally relevant, 60 provisionally irrelevant), threshold **0.5**. Metrics are against **AI-provisional labels**, not independent human ground truth.

| Class | Precision | Recall | F1 | Support |
| --- | ---: | ---: | ---: | ---: |
| Irrelevant (0) | 0.966 | 0.933 | 0.949 | 60 |
| Relevant (1) | 0.905 | 0.950 | **0.927** | 40 |
| Macro average | 0.935 | 0.942 | 0.938 | 100 |
| Weighted average | 0.941 | 0.940 | 0.940 | 100 |

**Accuracy:** 0.940 · **Confusion matrix:** TP 38, FP 4, TN 56, FN 2 · **Specificity:** 0.933.

This is a stress test, **not** an unbiased estimate of production precision, recall, or threshold calibration. Independent blinded annotation and representative evaluation remain necessary. Details: [testing evidence](.project-wiki/technical/testing.md) · [sample/annotation protocol](samples/humanoid_semantic_holdout_100/ANNOTATION_PROTOCOL.md).

## Documentation

[Project wiki](.project-wiki/INDEX.md) · [Kaggle production guide](kaggle/PRODUCTION.md) · [Dataset provenance](data/README.md)

## Step 1 — sector landscape

`pip install -r requirements-step1.txt` then `python src/step1_landscape.py` for the CPU preview. See [methodology and completion gates](.project-wiki/implementation/step1-plan.md) and [TIP extraction/runbook](.project-wiki/technical/step1.md). Preview is not a validated sector estimate.

## Step 3 — present value

1. **Extract (EPO TIP / BigQuery Standard SQL):** run [src/step3_extract.sql](src/step3_extract.sql) and export the result as a private local CSV (`step3_patstat_families.csv`, one row per DOCDB family for all 7,102 families in `data/final/humanoid_patents_final.csv`). Keep raw family-level PATSTAT exports local/private in line with EPO TIP terms.
2. **Score and report:** install `requirements-step3.txt` and run:

```bash
python src/step3_present_value.py step3_patstat_families.csv --cutoff 2025-12-31 --start-year 2010 --output results/step3
```

Outputs in `results/step3/`: [present_scores.csv](results/step3/present_scores.csv) (71 applicant lineages, 25 rankable, 47 active quadrant candidates, keyed on `lineage_id`) and [Step3_Present_Value_Report.pdf](results/step3/Step3_Present_Value_Report.pdf) (4-page landscape summary report). See [Step 3 runbook](.project-wiki/technical/step3.md).

## Step 0 — academic two-file implementation

See [Step 0 runbook](.project-wiki/technical/step0.md) for the minimal extraction and cleaning/filtering scripts, usage, and missing historical inputs. Legacy production implementations remain unchanged. No end-to-end equivalence claim.
