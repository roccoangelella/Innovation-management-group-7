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

In TIP, open `41_extract_present_value.ipynb` from the cloned repository root, set PATSTAT edition and last complete year, and Run All. Download `data/step3_local.zip` privately. See [Step 3 runbook](.project-wiki/technical/step3.md) for CLI and offline prototype. Original and supplementary PROD exports have been verified. Reproduce the working mature-portfolio ranking with `python src/step3_final.py data/step3_local.zip data/step3_local_supplement.zip outputs/step3_final` after installing `requirements-step3.txt`. Keep input ZIPs and generated family-level data private. Shared company identifiers and current ownership are not yet verified.

**Independent review (2026-12-01): FAIL for definitive company ranking.** Run `python src/step3_review_extract.py` in TIP to obtain `data/step3_local_review.zip`; see [review remediation](.project-wiki/technical/step3.md). Earlier scores are historical exploratory evidence, not release-ready.

**Dated review remediation:** `python src/step3_dated.py data/step3_local.zip data/step3_local_supplement.zip data/step3_local_review.zip outputs/step3_dated`. Current-company release remains blocked. For remaining source audit, run `python src/step3_source_audit.py` in the clone (no TIP queries) and return the private `data/step3_local_source_audit.zip`.

**Source and bootstrap remediation:** after running dated analysis and obtaining all four private ZIPs, use `python src/step3_source_sensitivity.py data outputs/step3_dated outputs/step3_source_sensitivity --draws 1000`. Do not commit generated abstracts or sample key. Source hash verified, historical release only; independent relevance and entity verification pending.

## Step 0 — academic two-file implementation

See [Step 0 runbook](.project-wiki/technical/step0.md) for the minimal extraction and cleaning/filtering scripts, usage, and missing historical inputs. Legacy production implementations remain unchanged. No end-to-end equivalence claim.

### Step 3 — feedback remediation (15 December 2026)
The [contemporary release](results/step3/contemporary/README.md) contains 71 scored applicant lineages, 45 handoff candidates, and the scored-applicant crosswalk. Run [step3_present_value.py](src/step3_present_value.py) with the three private TIP archives; [step3_regenerate.py](src/step3_regenerate.py) regenerates them. The 2010–2020 reviewed historical scores are retained; revised core/extended exclusion sensitivities remove Union Brother. Contemporary scores use 2010–2025 model-positive PI families published by 2025-12-31, with low-evidence bounds. Step 4 must join the candidate table on lineage_id. Current title, exact relevance-scope replay and final quadrant still unverified.
