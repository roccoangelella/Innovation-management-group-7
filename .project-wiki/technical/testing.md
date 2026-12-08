**2026-11-11 monitor startup regression:** Added notebook-level structural check in `kaggle/tests/test_wandb_live.py` to reject the broken Kaggle `venv`/`ensurepip` initialization and assert a scoped `pip --target` install, monitor-only `PYTHONPATH`, and native interpreter launch. `.github/workflows/kaggle_wandb_tests.yml` parses all notebook code with Python AST and executes journal-count tests. This does not substitute for live Kaggle 3.13 installation/runtime verification. Target acceptance is a W&B history/summary entry with `documents/analyzed > 0`, while GPU output must be auditable to the per-worker journals.

**2026-11-11 direct telemetry update:** 2026-11-11 — Direct W&B telemetry offline tests: `kaggle/tests/test_wandb_live.py` tests incremental unique-per-journal line counting, ignoring torn final appends, and detection of truncated journals. `.github/workflows/kaggle_wandb_tests.yml` parses Python monitor scripts and the Kaggle notebook cell and runs the synthetic counter regression. This proves only counter mechanics, not live W&B connectivity. The `verify_wandb` Actions job requires an actual nonzero W&B `documents/analyzed` value before claiming live document processing.

---
id: TECH-TESTING
type: technical
status: active
title: Testing
created: '2026-10-29'
updated: '2026-11-10'
tags: []
related: []
source_paths: []
confidence: confirmed
---

# Testing and evidence boundaries

- `python -m unittest discover -s tests -v`: offline tests for translation and source sampling.
- `python -m unittest discover -s kaggle/tests -v`: isolated tests for Kaggle input detection, native FP16 patch and evaluation. These cannot verify actual GPU behavior.
- `python kaggle/run.py --check`: verifies the chosen English-abstract input and optional attached label identifier set without downloading model weights.
- `python kaggle/run.py`: pilot inference; with a uniquely attached `humanoid_100_manual_labels.csv`, runs evaluation automatically. `python kaggle/evaluate.py --predictions ... --labels ...` evaluates existing predictions without GPU.

**Evidence (30 October 2026):** `samples/random_100/` contains 100 source-derived unmodified English abstracts. The supplied provisional annotation CSV has 98 negatives, **zero positives**, and 2 unresolved records (`93663023`, `24533336`). Its 100 IDs were checked against the stored source IDs with exact order. Unresolved rows must be excluded. On these labels, only false-positive behavior and specificity can be assessed, with sampling intervals; recall, precision, F1 and production threshold quality are not established. AI-assisted annotations require human adjudication.

**Observed Kaggle environment (2026-10-30):** T4 `cuda:0` with 14.6 GiB, 100 sample rows and 100 matching label IDs. Model checkpoint downloaded and reconstructed (9.10 GB). Model initialization failed *before inference* because torch 2.14.0/CUDA 13.0 and preinstalled torchaudio/CUDA 12.8 disagreed. See `kaggle/README.md`. `kaggle/run.py` now uninstalls optional torchaudio and preflights `transformers.AutoProcessor` in a fresh Python subprocess, with an offline mocked regression test under `kaggle/tests/test_run.py`. This repair has not yet been retested on a Kaggle GPU.

**Post-fix pilot evidence (2026-10-30):** user-supplied `predictions.csv` confirms successful output for all 100 matched English-family IDs, with no missing probabilities and all experimental `model_decision=0`. Mean probability 0.02950; maximum 0.43625 (`93663023`, unresolved). Conditional on the 98 provisional negative annotations, FP=0, TN=98, specificity=1.000 and 95% Wilson specificity interval approximately [0.9623, 1.000]. The two unresolved families are excluded. No positive annotations exist; positive-class precision/recall/F1 remain undefined. The model uses only `cuda:0`; multi-GPU implementation has NOT been benchmarked. This is not a production recall result.

**Unverified:** peak GPU/T4 memory utilization and total wall-clock throughput, positive-case precision/recall and calibration, translation endpoint/full-corpus coverage. The larger/model-comparison plan requires a separate positive-enriched sample and non-leaking calibration/test design.

## Curated challenge evaluation (2026-10-30)

The candidate miner (`src/mine_challenge_candidates.py`) searched 232,536 eligible original-English nonempty families not used in the first random sample: 1,735 explicit-terminology and 3,495 related-robotics candidate families (the rest generic or other). The assistant inspected original abstracts and wrote 50 provisional positive and 50 provisional negative labels independently of Decider predictions. The final set includes 30 hard robotics negatives, 10 lexical decoys, 10 clear negatives; positives cover locomotion, robot hands, perception, whole-body control and human-robot interaction. The original 100 families are excluded.

`src/assemble_humanoid_challenge.py` verifies selected IDs in the original source ZIP, exact English-abstract copies, label cardinality, and deterministic mixed order. GitHub Actions verified 100 matched unique label/input IDs, 50 per class, and evidence_quote as exact source substrings. The single-command `python kaggle/run.py --challenge --check` exercises the input/annotation handoff without GPU and is covered by CI.

**Validity caveat:** The purposive class balance and explicit-terminology discovery make the challenge non-representative and susceptible to lexical shortcuts. The set is useful for smoke tests and failure analysis, not for prevalence-dependent field precision. Labels remain AI-authored provisional judgments, not verified gold labels. If the team tunes prompts/thresholds after viewing challenge outcomes, it must use a different held-out set to report unbiased performance.

## Single labeled CSV isolation checks (2026-10-30)

The combined `challenge_100_labeled.csv` holds `docdb_family_id`, `abstract_en`, `label`, `needs_review`, `confidence`, `evidence_quote` and `reason`. `kaggle/run.py --challenge` uses the **same on-disk path** twice: `screen.py` extracts only ID/abstract for the model, and `evaluate.py` later reads labels and joins predictions by ID. A unit test changes the label and reason while holding the abstract fixed and asserts the model request is identical. The label is hidden from the model **request**, not from the file or process. CI generation checks combined-vs-split row equality, source-quote fidelity, and exact 100-row 50/50 counts. No new challenge GPU scores have been observed.

## Leakage and benchmark-difficulty audit — 2026-10-30

Code inspection confirms `kaggle/run.py --challenge` reads the combined labeled CSV in two separate steps: `kaggle/screen.py:rows()` yields only `(docdb_family_id, abstract_en)`, and `make_request(abstract)` gives Perplexity only `state=abstract` plus the fixed humanoid question. Only after the inference subprocess completes does `kaggle/evaluate.py` read `label` and compare IDs. A prior offline regression test counterfactually changes `label` and `reason` while holding `abstract_en` fixed and confirms the model request is unchanged. This rules out a direct annotation-column pathway in reviewed source code, **not** possible pretraining contamination or unobserved runtime behavior.

**Important uploaded-file attribution:** user-provided `predictions (1).csv` contained 100 IDs **exactly matching the first uniform-random sample** and **zero matching the separate 50/50 challenge**; all 100 model decisions were 0, with maximum probability 0.4362465. It does **not** demonstrate performance on the newer challenge. For that test, use `/kaggle/working/challenge_100/predictions.csv` and its `evaluation.json`, with `run_metadata.json` input hash for attribution.

**Benchmark shortcut baseline calculated from 100 committed challenge abstract/label pairs:** classify positive if the case-insensitive abstract contains whole-word `humanoid` or `anthropomorphic`. This yields TP=50, FN=0, TN=40, FP=10; **90% accuracy**, **100% recall**, **83.3% precision**, and **80% specificity** without any language model. This is partly structural: the challenge generator requires positive cases to contain an explicit term, and selection deliberately enriched to 50 positives/50 negatives. Thus even excellent scores on this test cannot independently demonstrate semantic reasoning or field precision; a terminology-blind positive set, independent annotation, and held-out realistic-prevalence test remain needed. Keep the source-derived counts and interpretations separate from GPU model results (not yet observed on challenge).

## Verified 100-case challenge predictions (2026-10-30)

User-uploaded artifacts: `predictions (2).csv`, `evaluation (1).json`, `run_metadata.json` (not committed to source repo). `run_metadata.input_sha256` matches the previously committed `samples/humanoid_challenge_100/sample_summary.json.files.challenge_100_labeled.csv.sha256`: `dfb1a9593e479cd5b1f82c79973f3d54d75c6de831f9e23e5b3f8f8bf8e93005`. All 100 prediction DOCDB IDs match the 100 labels (no duplicates/omissions); both files use 50 positive and 50 negative provisional reference judgments. At the exploratory threshold 0.5, TP=50, TN=50, FP=0, FN=0. Precision, recall, specificity, F1 and observed accuracy = 1.0. The minimum positive probability is 0.7360694628 (`91185849`); maximum negative probability 0.4912025484 (`63001358`), giving a probability-score gap 0.2448669144. Each of 10 lexical-decoy negatives was rejected.

Interpretation is confined to the assistant-curated 50/50 challenge, whose labels were authored using source abstracts and were not independently human-adjudicated. Wilson 95% interval for a 50/50 class-specific 50/50 success rate (sensitivity or specificity) is roughly [0.9287, 1.000] **conditional on those 50 selected cases** and does not overcome the nonprobability selection bias. All positive labels contain humanoid/anthropomorphic wording; the two-word baseline reaches 90% accuracy (TP=50, TN=40, FP=10, FN=0). Reviewed source code provides no path from `label`, `reason`, `confidence` or `evidence_quote` into Decider's request, but cannot rule out dataset-construction shortcuts or model pretraining exposure. The sample is not a valid independent prevalence-weighted estimate of real-world precision or calibrated production performance. OQ-001 is still open.

## Implicit/bipedal semantic stress set (2026-10-30)

Built by `src/mine_implicit_humanoid_candidates.py` (780 source-derived English candidates excluding the previous 200 families, with whole-word explicit-humanoid terminology removed) and `src/assemble_semantic_challenge.py` (100 independently selected source families, 40 biped/humanlike robotics positives, 60 exoskeleton/quadruped/general robotics negatives). Included annotated CSV `samples/semantic_challenge_100/semantic_100_labeled.csv`, blind-review input, evidence audit, original source rows and SHA-256 manifest. The code excludes exact previous family IDs and verifies source content, language, label counts, and no forbidden exact terms. GitHub Actions completed source generation and `python kaggle/run.py --semantic-challenge --check` preflight. No Perplexity predictions on the new sample are available yet.

**Shortcut benchmark:** Case-insensitive `humanoid|anthropomorphic` returns only negatives (60% accuracy); simple `biped|bipedal|two-legged|two-footed` yields TP35/TN56/FP4/FN5 (91%); excluding `exoskeleton` gives TP34/TN60/FP0/FN6 (94%). The new benchmark thus changes the cue from explicit humanoid to biped vs exoskeleton, rather than eliminating lexical separability. The positive relevance policy is **broader than** the model's original instruction: it includes biped-specific inventions. Evaluation must distinguish incorrect model decisions from differing relevance definitions. All annotations are AI-assisted and await independent blind human adjudication. It is a development stress test, not an unbiased held-out production estimate.

## Additional keyword-blind task benchmark

`src/assemble_semantic_holdout.py` enumerates 100 reviewed family IDs, validates **exact** source-ZIP original English abstracts, absence of specified overt human-shape terms, class balance 40/60 and disjointness from both previous 100-family samples. `.github/workflows/generate_semantic_holdout.yml` ran the source generation and checked 100 unique IDs, exact source evidence substring, same-order blind-review file, and class counts. `kaggle/run.py --dataset` is the unchanged input path; the ground-truth label is only read by evaluation after `screen.rows` yields ID and abstract. Output directory: `/kaggle/working/semantic_holdout_100/`. On the AI-provisional annotations, fixed lexical rules reach 60% for `humanoid|anthropomorphic`, 81% for biped terms, and 86% after simple exclusions, so apparent improvements should be compared with these baselines and independently adjudicated. The positive construct includes biped-specific humanlike locomotion, broader than Decider's initial explicit-humanoid-link criterion. The stress test is purposive, not representative, and no inference on these 100 has yet been observed.

## Semantic holdout live FP16 prediction audit — 2026-10-31

**Source evidence:** User-uploaded `predictions (3).csv` and the accompanying Kaggle `evaluation.json` content (pasted in chat). The uploaded 100-row predictions CSV has 100 unique DOCDB family IDs exactly matching `samples/humanoid_semantic_holdout_100/semantic_holdout_100_labeled.csv`; probabilities are finite, within [0,1], and `model_decision == (probability_relevant >= 0.5)` for all 100. Its comparison with the repository's AI-provisional labels reproduces: 38 TP, 56 TN, 4 FP, 2 FN, 94/100 correct; 90.48% precision, 95% recall, 92.68% F1 and 93.33% specificity. Wilson 95% intervals if interpreted as independent binomial observations: overall agreement [87.52%, 97.22%], sensitivity [83.50%, 98.62%], specificity [84.07%, 97.38%]; **selection bias and provisional labels invalidate population-generalization claims even with intervals**.

**Six disagreements with provisional labels:** FP=87874416 (biped mechanical chicken, 0.57116), 88669050 (biped mechanical chicken with manipulator, 0.80102), 63379503 (magnetic wall-climbing biped, 0.54513), 74860101 (human-worn biped exoskeleton, 0.69199). FN=86069862 (head/arm teleoperation and center-of-mass planning, 0.49372), 66259327 (waist/two-foot center-of-mass balance, 0.40078). All four provisional FPs occur in 10 selected nonhuman-biped/special-walker negatives; both FNs in 9 selected positive whole-body-task cases. No disagreements in the remaining selection groups. These are *label-model disagreements*, not verified classification errors.

**Comparison:** This particular additional holdout's simple lexical baselines were 60% for `humanoid|anthropomorphic`, 81% for biped words alone and 86% for a biped heuristic with exclusions, below the Decider's 94% against the same AI labels. The dataset has purposive 40/60 balance and task-oriented positives that exceed the existing `kaggle/screen.py` prompt's stricter explicit-humanoid-link criterion. Independent blind review and specification of the intended production relevance class are required **before** changing the prompt or threshold. Do not tune parameters on these 100 and then report this same set as an untouched test.


## 2026-11-10 production two-T4 offline acceptance

`kaggle/tests/test_production.py` exercises stable DOCDB-family sharding, plain CSV and single-CSV ZIP, original metadata preservation in filtered ZIP, immutable input provenance, failure on missing English text/incomplete statuses, duplicate/missing/invalid predictions, distinct GPU subprocess masks, translator-summary completion checks and exclusive lock cleanup. `kaggle/tests/test_journal.py` checks recovery of a torn final JSONL entry and rejection of corrupt/interior/unknown journal records. Run `python -m unittest discover -s kaggle/tests -v`; the existing Kaggle CI workflow watches `kaggle/**`. These are CPU/offline tests. **Still unverified:** two simultaneous model loads on real T4 GPUs, peak VRAM, full-source throughput/runtime, session persistence and translation corpus completeness.


## 2026-11-10 continuation from a partial translated ZIP

`python -m unittest discover -s tests -p test_complete_translation.py -v` validates the wrapper with mocked Gemrouter responses, source-faithful CSV/ZIP fixtures, preservation of previously translated records, final English `abstract`/`abstract_en` normalization, source-language provenance retention, exclusion of originally empty abstracts, and refusal to publish on API errors or mismatched source metadata. The new `translation_tests.yml` job passed all five tests at commit `720704b`. **Not inferred from these tests:** fidelity of machine translation, actual endpoint credentials/quota, full source archive preservation and successful GitHub push after completion. The completion workflow validates the real data and must produce its own run evidence.


## Rate/quota interruption and journal artifact recovery (2026-11-10)

Observed real Gemrouter HTTP 429 after 60 API attempts / 34 successful batches; 256 new English abstracts were journaled before workflow failure. No incomplete output was published, and the journal artifact was uploaded. Two new synthetic tests in `tests/test_complete_translation.py` cover a recovered journal without its secret-bearing manifest (including no repeated API calls for already translated families) and rejection of unknown DOCDB IDs. The workflow's push-triggered validation path restores the original journal artifact, validates against the source and seeded translations, and skips API/publish steps. This is a recovery-mechanism test, not evidence of quota replenishment.


## 2026-11-11 production Kaggle/W&B operational validation

Dual-T4 worker supervisor now emits parseable `PROGRESS_JSON` lines containing only aggregate operational metrics and optional two-GPU `nvidia-smi` utilization; runtime budget terminates workers and leaves journals for resumption without premature full merge. The Kaggle notebook restores a verified checkpoint from an optional previous Kaggle input, pins the GitHub source commit and archives journals on completion or error. GitHub-only W&B monitor converts Kaggle logs to line charts for processed patents, per-worker throughput, GPU memory/utilization and provisional positive rate, but cannot estimate human-label accuracy. Source-code changes require offline tests and live two-T4 inference checking; W&B metrics are runtime observability, not model validation evidence.


## 2026-11-14 incremental batch acceptance checks (prepared)

Added `tests/test_novel_pipeline.py` for a synthetic two-schema translation, non-overlap rejection, metadata-preserving English normalization, end-output SHA256/family-coverage checks and notebook Python AST parsing. `kaggle/validate_novel_resume.py` reconstructs the exact SHA256-partitioned two-worker input and checks the resumable journal's IDs, model/prompt, source hash and decisions before mounting it. `kaggle/validate_novel_output.py` checks complete predictions, hashes and original metadata fields in the filtered archive. The new GitHub workflow runs syntax/compatibility tests before consuming GemRouter quota. These tests and guards were authored but no live Kaggle/GemRouter run has occurred; successful actual Actions tests, model load, GPU count, outputs and W&B delivery are future acceptance evidence.


2026-11-25: Step 1 synthetic tests and CPU source-preview CI added; inspect the workflow result for execution evidence. Real TIP PROD enrichment and pinned SBERT run not verified. [Runbook](step1.md).

2026-11-25 — [GitHub Actions run 45583655627](https://github.com/roccoangelella/Innovation-management-group-7/actions/runs/45583655627) succeeded: six synthetic tests passed; the actual source-only preview processed all 7,102 family IDs with matching source SHA256, 7,026 within 2000–2026, zero missing year proxies. TF-IDF K-means k=10 used all 7,102 abstracts, cosine silhouette (1,000-sample) 0.01032546, two-seed ARI 0.59438722. Weak cluster separation and imperfect stability; do not interpret clusters as final technology segments. [Eight-file artifact 15007242429](https://github.com/roccoangelella/Innovation-management-group-7/actions/runs/45583655627/artifacts/15007242429), expires 2027-02-23; ZIP SHA256 `449e60ff463c2e419b5c202a02f0c70633c15e694459588893aac31576308373`. PROD metadata, validated relevance and patent-SBERT inference remain unverified.

2026-12-05 — Three local relevance finalization tests passed (vote, quote/ID validation, IPC refit and eligibility). Actual data baseline reproduced; full census run blocked on 1700 missing labels.

2026-12-05: offline tests for Gemrouter quote/ID validation, benchmark rejection, AES-GCM authentication and second-pass disagreement added; live API execution pending.

Gemrouter offline suite includes synthetic end-to-end gate rejection (no production records) and encrypted resume (no reclassification of validated rows). Push on main runs tests only; manual dispatch required for API use.

2026-12-05 — GitHub Actions push run 47507629652 (commit 9bd7b259f9679e8cf141b4eb8920bdd4e5760a55): offline job completed successfully, including dependency install and unittest suite (six tests); API classification job skipped as intended. No live Gemrouter call or benchmark result yet. Private plan verified locally against the pinned source and original 18 blinded batch digests; 100 reference records and 1700 remaining abstracts. Secret setup and manual dispatch still required.

Added roundtrip, tampering and rotated-secret synthetic tests; CI pending.

2026-12-05 — corrected bootstrap run 47508128292 succeeded and exposed only the public transport key; eight offline tests passed. Original private plan was compacted and reconstructed locally with exact equality to all 18 batches, 1800 anonymous IDs and 100 reference labels. Sealed using ephemeral X25519/HKDF/AES-GCM; ciphertext only in .github/step3_review_plan.enc.json. Launching benchmark and gated production via exact commit message. No new secret or manual dispatch needed. Live benchmark not yet evaluated.

2026-12-08 — live run 47508266926 completed unsuccessfully on Dec 5 after passing benchmark: exact agreement .83, Cohen kappa .669325, CORE precision 1.0, recall .885714, F1 .939394, broad precision .987805, recall .910112, F1 .947368. All predefined gates passed. Against provisional AI consensus, not human truth. Final log: 1344 primary labels including 100 benchmark, 13 secondary, 407 attempts; 1200 complete production abstracts in batches 02–13, 44 primary labels in batch 14, 456 production primary labels missing. Stop exception exact reason masked by transport wrapper (time budget plausible, not verified). Encrypted artifact 15931113114 is present, unexpired, size 605265 bytes, GitHub digest sha256:b76c781e7b5eb2232bdf6e435b0884fb1afee5bcb9bbf0435a9b5b030783f021. Authentication and exact contents require runner restore. Resuming by explicit one-time main push trigger from that run, requiring restored checkpoint before API calls; model, prompt, plan and benchmark unchanged. Added safe Stop reason logging. No rankings yet; final private intake remains required.
