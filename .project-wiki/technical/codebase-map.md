---
id: TECH-CODEBASE-MAP
type: technical
status: active
title: Codebase Map
created: '2026-10-29'
updated: '2026-11-12'
tags: []
related: []
source_paths: []
confidence: confirmed
---

# Repository map

| Path | Current responsibility |
| --- | --- |
| `src/sql_queries.py` | TIP/PATSTAT export using CPC prefixes; one CSV in ZIP |
| `src/translate_abstracts.py` | Whole-corpus translation, batch validation, journal, English CSV |
| `src/complete_translation.py` | Verify existing committed partial English ZIP against original source, seed journal, finish missing family abstracts and normalize completed English ZIP |
| `.github/workflows/complete_translation.yml` | GitHub Actions Gemrouter secret-based completion, fail-closed validation and replacement commit |
| `tests/test_complete_translation.py` | Mocked API tests for partial-to-final continuation and refusal to publish incomplete or mismatched source data |
| `.github/workflows/translation_tests.yml` | Runs completion code's synthetic tests on GitHub without contacting Gemrouter |
| `src/sample_abstracts.py` | Distinct 90/10 multilingual and CPC-diverse sampling implementation (generation not confirmed) |
| `src/sample_random_100.py` | Fixed-seed uniform 100-family sampling from nonempty original-English abstracts; source-preserving outputs |
| `samples/random_100/` | Generated 100-family labeling/full/translation CSV/ZIP and native-English Kaggle input, with manifest |
| `samples/LABELING_PROMPT.md` | Independent abstract-only annotation protocol |
| `tests/` | Offline tests for sampling and translation |
| `src/mine_challenge_candidates.py` | Keyword-assisted recall into a candidate pool for *human-style review*, not automatic labels |
| `src/assemble_humanoid_challenge.py` | Source-faithful curated dataset generator producing a combined abstract-and-label CSV and legacy split CSVs, with annotation/ID checks |
| `samples/humanoid_challenge_100/` | Curated 50/50 English case-control challenge, one combined `challenge_100_labeled.csv` for scoring and evaluation, legacy split CSVs, evidence audit and provenance |
| `src/mine_implicit_humanoid_candidates.py` | Mine disjoint non-humanoid-word English patent candidates for independent semantic review |
| `src/assemble_semantic_challenge.py` | Materialize a source-authentic 100-family 40/60 challenge, evidence audit and hashes |
| `samples/semantic_challenge_100/` | New combined dataset with 40 provisional biped-related positives and 60 negatives, blind input, evidence and summary |
| `src/mine_keyword_blind_candidates.py` | Seeded original-English keyword-blind candidate discovery for additional holdout; no relevance labels from regex |
| `src/assemble_semantic_holdout.py` | Exact-source 100-family semantic challenge generator (40/60 AI provisional) with disjointness and lexical-cue checks |
| `samples/humanoid_semantic_holdout_100/` | Disjoint combined labeled CSV, blind review, source audit, candidate pool, manifest and protocol |
| `kaggle/run.py` | One-command Kaggle launcher (`--challenge` for committed single-CSV 50/50 challenge; `--dataset PATH` for external combined input): discover English CSV and labels, check GPU, download pinned model, install dependencies; remove mismatched unnecessary torchaudio; verify AutoProcessor import in fresh interpreter; patch native FP16 loader and execute inference |
| `kaggle/screen.py` | Native Perplexity Decider Flash v1.2 abstract-only inference: `rows` yields only ID/abstract and `make_request` sends only abstract text and fixed question; FP16 and journal checks |
| `kaggle/evaluate.py` | Manual-label evaluator: unresolved labels excluded; confusion matrix, specificity/FPR/Wilson CI; null positive-class metrics when 0 positives; case-level CSV |
| `kaggle/tests/test_run.py` | Synthetic/no-GPU launch preflight and dtype patch tests |
| `kaggle/tests/test_evaluate.py` | Synthetic evaluation tests for negative-only labels, unresolved cases and mismatched IDs |
| `kaggle/notebook_cells.py` | Minimal single-command Kaggle invocation |
| `kaggle/README.md` | Kaggle FP16 environment, input, auth, output and evaluation contract |
| `data/raw/humanoid_patents.zip` | Original tracked TIP/PATSTAT candidate extract; 238,824 families |
| `data/translated/humanoid_patents_en.zip` | Validated English-abstract corpus; 237,538 eligible families |
| `data/translated/humanoid_patents_en_summary.json` | Translation coverage and SHA256 provenance |
| `data/filtered/filtered_patents.zip` | Validated 3,116-family provisional relevant subset |
| `data/filtered/production_summary.json` | Dual-T4 screening summary and source/output hashes |
| `README.md` | Main data operations |
| `pyproject.toml` | Python >=3.12 metadata |
| `.gitignore` | Ignores secrets and outputs |

| `kaggle/production_run.py` | Full-corpus dual-T4 entrypoint: translated-dataset completion gate, GPU validation, FP16 setup, two worker processes |
| `kaggle/production.py` | Streaming CSV/ZIP validation, deterministic DOCDB shard split, GPU masks, checked merger, metadata-preserving compressed filtered export |
| `kaggle/tests/test_production.py` | Offline synthetic production sharding, export, resume, validation and GPU-mask tests |
| `kaggle/tests/test_journal.py` | Offline torn-append recovery and invalid journal tests |
| `kaggle/PRODUCTION.md` | Production Kaggle usage, input contract, evidence and GPU acceptance gates |

Run `python -m unittest discover -s tests -v` for existing offline tests and `python -m unittest discover -s kaggle/tests -v` for Kaggle launcher/evaluator tests. Kaggle live model execution and FP16 accuracy remain unverified. Full-corpus dual-T4 screening and output integrity were independently verified on 2026-11-12. Relevance adjudication, landscaping, valuation and quadrant implementation remain pending.


## 2026-11-14 novel-family batch

- `data/new_humanoid_patents.zip`: novel-only nine-field PATSTAT DOCDB extract.
- `src/translate_novel_patents.py`: source-baseline ID intersection audit, GemRouter journal and English normalization.
- `.github/workflows/novel_patents_pipeline.yml`: manual translation-before-Kaggle execution and private dataset staging.
- `kaggle/novel_kernel/production.ipynb`: independent 2×T4 inference and batch-specific W&B count.
- `kaggle/validate_novel_resume.py`, `kaggle/validate_novel_output.py`: strict journal/source and final dataset provenance gates.
- `tests/test_novel_pipeline.py`: synthetic compatibility checks (live launch pending).


## 2026-11-15 final unified dataset publication

- `src/build_final_humanoid_dataset.py`: deterministic two-source merger; expects the original and novel screened ZIPs and their production summaries, validates source SHA256 and original column contracts, rejects duplicate DOCDB family IDs within or between cohorts, and emits numeric-ID-sorted final CSV with `source_query` provenance.
- `.github/workflows/publish_final_humanoid_csv.yml`: explicit-message/manual GitHub Actions export and push; downloads validated novel run 43710629726's artifact, verifies full output SHA256 and 7,102 unique families, then commits only `data/final/humanoid_patents_final.csv`.
- `data/final/humanoid_patents_final.csv`: 7,102 provisional model-positive families (3,116 original; 3,986 novel); record schema and source-specific CPC meanings in `data/README.md`.


Step 1: `src/step1_extract.py` (TIP metadata + denominators), `src/step1_landscape.py` (fractional indicators and figures), `src/step1_semantic.py` (exploratory clustering), `config/step1.json`, `tests/test_step1.py`, `.github/workflows/step1_preview.yml`. See [runbook](step1.md).

## Step 3 present value prototype (2026-11-30)

- `41_extract_present_value.ipynb`: root TIP launcher.
- `src/step3_extract.py`: normalized PATSTAT exports with manifest.
- `src/step3_score.py`: provisional offline score and weighting sensitivity.
- `tests/test_step3.py`: synthetic query scope and aggregation tests.

See [runbook](step3.md); live extraction and scoring not verified.

- `src/step3_supplement.py`: PROD family-type audit and IPC classification export; execution pending.

- `src/step3_final.py`: actual two-archive verified mature PI portfolio scoring, IPC cohorts, sensitivity, bootstrap and figures. `tests/test_step3_final.py` and `requirements-step3.txt` support reproduction.

- `src/step3_review_extract.py`: post-review pinned-source check and private dated citation/grant/member export; live execution pending.

- `src/step3_dated.py`: three-archive dated historical benchmark, fixed-universe sensitivity, group scenario, recent observed applicant names. `src/step3_source_audit.py`: private pinned-source and IPR reconciliation helper.

- `src/step3_source_sensitivity.py`: actual-source subset sensitivity, refitted sector-family bootstrap and blinded sample; uses private ZIPs and dated historical outputs.

- `src/step3_relevance_finalize.py`: validated review intake, provisional majority decisions, coverage bounds and gated strict/extended scope scoring; `tests/test_step3_relevance_finalize.py` verifies vote, validation, refitting and eligibility. Private data stay outside Git.

- src/step3_gemrouter_review.py, .github/workflows/step3_gemrouter_review.yml: benchmark-gated semantic API review, encrypted checkpoint and results, no public plaintext; tests in tests/test_step3_gemrouter_review.py.

- `src/step3_review_transport.py`: one-time sealed plan delivery; tests in `tests/test_step3_review_transport.py`.

- `results/step3/historical/`: aggregate relevance-corrected historical strict and extended scores, scenario comparisons and bootstrap diagnostics. Private full-precision result package contains replay/intake, scope robustness scripts and charts. Never commit individual labels or family-level PATSTAT records.

- `results/step3/corporate/`: corporate evidence registry, watchlist, and aggregate scenario summary. Full executable scenario and registry scripts supplied in corporate reconciliation package. Raw PATSTAT and individual labels remain private.

- `results/step3/audit/`: aggregate independent-arithmetic audit and residual-risk reconciliation. Executable audit.py and exact private inputs are in the separate reviewer packet (not public Git).

- `results/step3/audit/post_review/`: external verdict disposition, benchmark confusion and additional sensitivity aggregates. Private corrected intake/reconciliation scripts and immutable reviewer evidence are supplied separately.

- `results/step3/audit/final_freeze/`: final historical release disposition, exact artifact/manifest hashes, EP-only erratum and downstream gates. Immutable full archives/reviewer report remain private.


Academic Step 0 entry points: `src/step0_extract.py`, `src/step0_clean_filter.py`. See [runbook](step0.md) for scope and unresolved inputs.
