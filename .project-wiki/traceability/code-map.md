# Evidence to implementation

| Requirement or evidence | Code | State |
| --- | --- | --- |
| Kickoff slide 9: DOCDB-family data | `src/sql_queries.py` | Implemented candidate export; year discrepancy |
| Global multilingual inclusion | `src/sql_queries.py`; `src/translate_abstracts.py` | Captured; translation implementation pending real full-corpus verification |
| Kickoff slide 9: hand-validate ~100 random families | `src/sample_random_100.py`; `samples/random_100/`; `samples/LABELING_PROMPT.md` | Actual source draw generated; AI-assisted labels received, pending independent adjudication; no positives in current 100 |
| Positive-enriched relevance challenge | `src/mine_challenge_candidates.py`; `src/assemble_humanoid_challenge.py`; `samples/humanoid_challenge_100/`; `kaggle/run.py --challenge` | Single combined source-grounded abstract + provisional 50/50 label CSV and legacy split files generated; model inputs isolated to abstract only; challenge GPU inference and human adjudication pending |
| Implicit biped/humanlike semantic stress test | `src/mine_implicit_humanoid_candidates.py`; `src/assemble_semantic_challenge.py`; `samples/semantic_challenge_100/`; `kaggle/run.py --semantic-challenge` | New source-faithful 100-family 40/60 provisional set materialized; lacks explicit humanoid terms; baseline lexical accuracy still high, no GPU evaluation yet |
| Abstract-only calibrated relevance | `kaggle/run.py`; `kaggle/screen.py`; `kaggle/evaluate.py` | FP16 pilot and unresolved-aware evaluator implemented; provisional negative-only labels received; GPU validation, positive examples and threshold selection open |
| Sector trends (kickoff p. 11) | `src/step1_extract.py`, `src/step1_landscape.py`, `src/step1_semantic.py`, `tests/test_step1.py` | MVP implemented; TIP PROD, relevance and interpretation pending |
| Competition, PEST | None | Planned |
| Present score (kickoff p. 13) | `41_extract_present_value.ipynb`, `src/step3_extract.py`, `src/step3_score.py`, `tests/test_step3.py` | Prototype; actual PROD export, validation and final ranking pending |
| Future score and Magic Quadrant | None | Planned |
| Electrolux strategy recommendation | None | Planned |
| Translation behavior | `src/translate_abstracts.py`; `tests/test_translate_abstracts.py` | Implemented; offline-tested |
| Kaggle FP16 setup | `kaggle/run.py`; `kaggle/tests/test_run.py` | Pinned model/dtype conversion, local tests authored; GPU verification pending |

| Keyword-blind additional semantic challenge | `src/mine_keyword_blind_candidates.py`; `src/assemble_semantic_holdout.py`; `samples/humanoid_semantic_holdout_100/`; `kaggle/run.py --dataset` | 100 source-verified families, 40/60 AI provisional labels, no overt humanoid cues and no overlap with first 200; held-out GPU predictions and human adjudication pending |

| Dual-T4 full-corpus filtering (2026-11-10) | `kaggle/production_run.py`; `kaggle/production.py`; `kaggle/tests/test_production.py`; `kaggle/tests/test_journal.py`; `kaggle/PRODUCTION.md` | Code implemented and CPU-tested; source completion, live dual-T4 capacity/throughput and relevance threshold calibration pending |

| Resume remaining non-English patent abstracts from partial committed archive | `src/complete_translation.py`; `src/translate_abstracts.py`; `.github/workflows/complete_translation.yml`; `tests/test_complete_translation.py` | Reconstructed verified journal and fail-closed full English ZIP export implemented and mocked tests passed; live endpoint completion and source-coverage audit pending |

| Full-corpus Kaggle dual-T4 execution and live W&B telemetry (2026-11-11) | `.github/workflows/kaggle_production.yml`; `kaggle/production_kernel/production.ipynb`; `kaggle/production.py`; `kaggle/production_run.py`; `kaggle/monitor_kaggle.py`; `kaggle/PRODUCTION_WANDB.md` | Production launch preparation implemented: private HF mirror, source-pinned dataset, distinct GPUs, journal checkpoint and aggregate W&B charts; live execution and 237,538-family merge require verification |

| Novel to 64-CPC PATSTAT families, translated with source metadata and independently screened (2026-11-14) | `data/new_humanoid_patents.zip`; `src/translate_abstracts.py`; `src/translate_novel_patents.py`; `.github/workflows/novel_patents_pipeline.yml`; `kaggle/novel_kernel/production.ipynb`; `kaggle/validate_novel_resume.py`; `kaggle/validate_novel_output.py`; `tests/test_novel_pipeline.py` | Manual-only incremental pipeline prepared, not executed; zero-overlap, completeness and output provenance gates configured |

| 2026-11-15 source-verified final positive-only CSV | `src/build_final_humanoid_dataset.py`; `.github/workflows/publish_final_humanoid_csv.yml`; `data/final/humanoid_patents_final.csv` | Verified and published by Actions run 43720922493; 7,102 unique family IDs; original cohort 3,116, novel cohort 3,986; zero cross-cohort overlap; exact output SHA256; human adjudication still pending OQ-001 |

| Step 3 observed coverage gaps | `src/step3_supplement.py` | Follow-up extraction authored; actual PROD upload verified, definitive scoring blocked by coverage and entity mapping |

| Step 3 actual two-export scoring | `src/step3_final.py`, `tests/test_step3_final.py` | Working mature-portfolio analysis executed locally; shared firm IDs and current ownership not verified |

| Step 3 adversarial review remediation | `src/step3_review_extract.py`, `src/step3_final.py` | Initial repairs and follow-up extraction; definitive release blocked |

| Dated historical Step 3 corrections | `src/step3_dated.py`, `src/step3_source_audit.py` | Real dated data processed; source-origin helper pending execution; current-firm release blocked |

| Source audit and refitted uncertainty | `src/step3_source_sensitivity.py`, `src/step3_source_audit.py` | Real-data baseline reproduced, source scope verified, 1,000 resamples; relevance labels and title unresolved |

| Blinded relevance evidence and core-scope release gate | [Step 3 audit](../technical/step3.md), [relevance alert](../alerts/ALERT-20261204-001.md) | First stratified assessment verified; individual mature census and adjudication pending |

| Repeat blinded review | [Step 3 audit](../technical/step3.md) | 91% agreement, kappa .809; 150/1890 mature labels delivered, full census and adjudication pending |

| Relevance-aware scoring and incomplete-input gate | `src/step3_relevance_finalize.py`, `tests/test_step3_relevance_finalize.py` | Real-data baseline reproduced, 3 local tests passed; 1700 classifications pending, historical-only |

| Automated remaining abstract assessment | src/step3_gemrouter_review.py, .github/workflows/step3_gemrouter_review.yml | Benchmark and validated output gates implemented; live execution pending |

| Private plan transport | `src/step3_review_transport.py` | Bootstrap and authenticated envelope; live check pending |

| Completed historical relevance-aware scope and robustness analysis | `src/step3_relevance_finalize.py`, `results/step3/historical/` | 1890/1890 mature labels verified, 19/20 strict/extended historical lineages; current entity/ownership and independent review remain gates |

| Corporate identity screening and attribution sensitivity | `results/step3/corporate/` | Historical baselines reproduced; disputed Union Brother held out of proposed standalone roster; group scenario explicit; legal title and Step 4 alignment open |

| Final independently implemented numerical audit | `results/step3/audit/` | 87 checksum entries, 21 tables, 11,340 family cells, 307 company cells, 1,940 quotes; PASS historical-only; external sign-off not obtained |

| External independent review and post-review corrections | `results/step3/audit/post_review/`, `src/step3_dated.py` | Computational PASS, historical CONDITIONAL PASS, current-company FAIL; citation wording corrected, extra sensitivity reproduced, no frozen scores or labels changed; private replay hardened |

| Second independent review and historical freeze | `results/step3/audit/final_freeze/` | Computational PASS and historical PASS; current-company FAIL; frozen archive and manifests pinned; no historical blockers or numerical changes; new scoring domain checks and final builder packaging pending |

| Final independent review confirmation | `results/step3/audit/final_freeze/final_review_confirmation.json` | Exact-rational review code rerun locally, 17,010 family fields and 507 ranking cells match; 28 findings, zero historical blockers; T01/T02 documentation only |

| Step 0 academic consolidation | `src/step0_extract.py`; `src/step0_clean_filter.py` | Implemented interface; missing historical V3/enrichment SQL and validation artifacts; end-to-end replay unverified |
