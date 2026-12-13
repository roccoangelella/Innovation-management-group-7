2026-11-25 — Added Step 1 methodology, local TIP metadata export, CPU preview, fractional landscape analysis, exploratory text clustering and synthetic CI. No source data altered; final PATSTAT and validation gates remain open.

2026-11-15 — Published the unified positive-only `data/final/humanoid_patents_final.csv` to main (7,102 unique DOCDB families, 3,116 original + 3,986 novel, zero overlap). Source ZIP SHA256/metadata/provisional positive-decision checks and final CSV SHA256 `de06e29a8c9053a80183ee3ed2e739d6e552892c528f8b93cb348adc70fc6132` passed in Actions run 43720922493; published in commit 851cad5. Original source archives retained; 0.5 threshold and relevance remain provisional.

2026-11-14 — Prepared a explicitly authorized incremental patent pipeline for `data/new_humanoid_patents.zip`: explicit second PATSTAT schema, zero-overlap check against original DOCDB families, source-bound GemRouter translation with journal recovery, private per-run Kaggle dual-T4 screening, dynamic W&B counters, validated resume and complete-result digest/ID gates. Existing original-corpus files and production workflow remain unchanged. No API or GPU run was triggered.

2026-11-12 — Organized production data into `data/raw/`, `data/translated/` and `data/filtered/` via content-preserving Git moves. Updated source readers, output publishing workflows, production notebook and project documentation. Disabled automatic Kaggle GPU workflow launch when changing YAML. Retained full 237,538-prediction historical Actions artifact and 3,116-family validated filtered dataset. The legacy Gemrouter translation-completion workflow was also made manual-only and idempotent: when the committed translated summary already shows complete coverage and raw/English SHA256 hashes match, it verifies that result and skips historical partial-checkpoint restoration instead of failing on a stale journal.

2026-11-12 04:37 CET — Read-only run 43113911453 identified that Kaggle automatically expanded the uploaded PRIVATE humanoid-checkpoint.zip into the six expected manifest/session/worker journal files. Original source and 128,533 unique predictions (61,695 + 66,838) passed strict offline validation again; no inference was launched due to an incorrect check for a literal ZIP. Updated workflow to verify the six nonempty expanded files and notebook to mount those journals with strict fail-closed validation, preserving original GitHub artifact and existing Kaggle dataset. Next run must verify actual nonzero resumed cumulative W&B progress before claiming new predictions. Evidence: https://github.com/roccoangelella/Innovation-management-group-7/actions/runs/43113911453.

2026-11-11 23:40 CET — Resume retry diagnosis: original Actions run 43012383316 completed with durable checkpoint artifact 13872887675. Resume run 43071759641 recovered and strictly validated 128,533/237,538 unique predictions (worker counts 61,695 and 66,838; 109,005 remaining), including source/model/shard identity. Kaggle acknowledged PRIVATE dataset creation at roccoangelella/humanoid-production-resume-43012383316, then immediately returned HTTP 403 on dataset file listing; therefore no resumed Kaggle notebook was submitted. Replaced unsafe duplicate-create behavior with bounded read-only verification of the existing private dataset and fail-closed handling of persistent access errors. Original artifact remains retained; no rescore/retranslation authorized. Evidence: https://github.com/roccoangelella/Innovation-management-group-7/actions/runs/43071759641.

2026-11-11 — Confirmed real nonzero inference progress via independent W&B verifier (204/237,538 families at 11:37 UTC, run kd2vlyzi) after Kaggle monitor startup fix. Added a read-only GitHub Actions workflow to report latest W&B counters and Kaggle status without resubmitting the model.

2026-11-11 — Fixed Kaggle Python3.13 W&B monitor startup: `venv` failed `ensurepip` before GPU inference, causing a 30-minute W&B nonzero-progress timeout. Replaced `venv` with `pip install --target` into an isolated directory, passed `PYTHONPATH` only to the direct W&B child process, and added an offline notebook regression test. Retained the same complete 237,538-family corpus, two T4 inference workers and W&B count gate. New live outcome pending.

2026-11-11 — Added bounded queue-aware retry for the two-T4 Kaggle production submission after Kaggle rejected a third simultaneous batch GPU session; adjusted GitHub Actions submission job timeout to 355 minutes. Preserves notebooks/results and refuses undocumented session cancellation or unexpected submission errors. Live direct W&B progress awaits a free GPU slot.

**2026-11-11 direct telemetry update:** 2026-11-11 — Replaced Kaggle-log-based W&B mirroring with direct per-worker prediction journal telemetry in the Kaggle runtime. Added private one-run W&B credential provisioning via repository secret, isolated W&B monitor venv, 30-second cumulative counters and worker rates, explicit W&B nonzero API verification, offline journal tests, and credential cleanup. Revised production runbook and project wiki.

**Operational update:** 2026-11-11 — Repaired initial Kaggle production launch errors (private model mount path mismatch and W&B kernel slug mismatch). Added manifest-based private model discovery, canonical Kaggle notebook ID extraction, and structured log parsing.

# CHANGELOG

2026-10-29 — Documentation baseline: project wiki created; application code unchanged.

2026-10-30 — Integrated provisional English-only random-sample label comparison into Kaggle pilot; unresolved labels excluded and zero-positive evaluation limitations documented. Live Kaggle inference not yet verified.

2026-10-30 — Kaggle FP16 pilot: repaired TorchAudio CUDA mismatch blocking Transformers AutoProcessor, added dependency preflight and regression test; Kaggle GPU rerun remains pending.

2026-10-30 — User-supplied Kaggle predictions verify a completed 100-family single-T4 pilot after the dependency fix. No positives in the provisional labels; production two-T4 data parallelism is a proposed throughput optimization, not implemented or benchmarked.

2026-10-30 — Created separate source-faithful 100-family, English-only 50/50 relevance challenge with assistant-authored provisional labels, 30 hard robotics negatives, 10 lexical decoys and 10 clear negatives. Added reproducible generator, GitHub Actions validation, and isolated Kaggle `--challenge` run; human adjudication and model inference pending.

2026-10-30 — Consolidated curated 100-family challenge into one source-faithful labeled CSV with `--dataset` / `--challenge` CLI. The model receives abstract text only; the evaluator compares the provisional reference labels afterward. Retained backward compatibility with split files and added isolation tests.

2026-10-30 — Audited direct label leakage and benchmark difficulty. The newly uploaded predictions were for the old random sample, not the new challenge. Decider source only receives abstract text; a keyword baseline attains 90% on the intentionally selected 50/50 challenge, so strong scores would not yet prove semantic generalization.

2026-10-30 — Verified user-uploaded 100-case curated challenge predictions against SHA-matched combined dataset and provisional AI labels: TP=50/TN=50/FP=0/FN=0; no direct label-column leakage in reviewed source, but benchmark is purposively enriched and vulnerable to lexical shortcuts. Independent adjudication/held-out validation still needed.

2026-10-30 — Added non-keyword, English-only 40/60 semantic challenge from 100 previously unused patent families, isolated Kaggle `--semantic-challenge` CLI, provenance and wiki. No explicit humanoid/anthropomorphic terms, but simple biped-vs-exoskeleton baseline still 94%; annotations AI-assisted, not human gold labels.

2026-10-30 — Generated and source-verified a separate 100-case original-English keyword-blind humanoid task challenge with 40/60 provisional labels, baseline checks (60–86%), blind-review file, and explicit Kaggle `--dataset` evaluation command. Human adjudication and live GPU results pending.

2026-10-31 — Verified live 100-family no-overt-cue FP16 semantic-holdout run: 38 TP, 56 TN, 4 FP, 2 FN against AI-provisional 40/60 labels at threshold 0.5; six disagreements concentrated in nonhuman-biped and whole-body-task cases. Production relevance definition, label adjudication and calibrated threshold remain open.

2026-11-10 — Implemented two-T4 full-corpus native FP16 relevance filtering: translated CSV/ZIP input validation, optional completed translation-summary gate, stable disjoint DOCDB-family sharding, two independent resumable GPU workers, strict ID/probability-complete merge, metadata-preserving ZIP export and per-run SHA256 provenance. Extended inference journal corruption recovery and added CPU tests and Kaggle production operating guide. Live dual-GPU validation and calibrated relevance policy remain outstanding.

2026-11-10 — Added source-validated completion of the committed 236,513-family translated ZIP using the existing Gemrouter translator and repository Actions secrets. Implemented journal reconstruction, API continuation for the 1,025 pending nonempty abstracts, English abstract normalization, source family conservation, stop-on-incomplete behavior, production input verification, and conditional replacement of `humanoid_patents_en.zip` plus a source/provenance summary. Offline 5-case regression passed; live endpoint and dataset publication results pending.

2026-11-10 — Gemrouter translation completion run stopped on HTTP 429 at 236,769/237,538 source-eligible abstracts (256 new translations), leaving 769 pending. GitHub Actions preserved the resumable journal artifact and did not publish a partial replacement. Updated source validation and tests to restore from a journal-only artifact, and GitHub Actions workflow to download the prior journal, validate on push without API calls, require explicit dispatch for resumed requests, and retain new checkpoint artifacts 30 days.

2026-11-11 — Enabled an explicitly authorized one-shot GitHub push-triggered Gemrouter translation resumption from validated journal in run 42857129812 (769 families outstanding), using an exact commit-message gate so unrelated pushes remain validation-only. Publication remains conditioned on all source-eligible abstracts being translated and validated, and journaling remains resumable on quota errors.

2026-11-11 — Prepared full production Kaggle submission using both T4 GPUs on the completed 237,538-family corpus. Added a private Hugging Face checkpoint mirror under GitHub/Kaggle credentials, source-pinned notebook, W&B GitHub-secret-only log relay, 30-second aggregate progress and actual GPU telemetry, 300-minute session checkpointing, and workflow artifact retention. No independent positive-label calibration is claimed; live GPU execution and full output completeness are external acceptance gates.

2026-11-11 — Add source-verified dual-T4 continuation from original 128,533-family checkpoint, retaining the original artifact and private credentials; see project status and deployment.

2026-12-04 — Verified first blinded relevance review and stratified estimates; historical Step 3 release remains blocked because estimated mature CORE share is 51.90%. Prepared full mature blinded audit and repeat sample; see [Step 3](../technical/step3.md).

2026-12-04 — Verified partial extended audit and repeat agreement; split remaining 1740 abstracts into single-batch assignments. Release remains blocked.

2026-12-05 — Implemented gated relevance-aware historical scoring and review intake. Reproduced baseline on actual data; 190/1890 reviewed, no corrected rankings released.

2026-12-09 — Second independent review passes frozen-input reproducibility and historical academic submission; historical Step 3 frozen, no score or label changes. Current-company/Magic Quadrant release remains blocked. [Runbook](../technical/step3.md).

2026-12-09 — Final independent review confirms historical PASS; exact arithmetic locally reproduced, two low-severity clarifications T01/T02 documented, frozen analysis unchanged. Current-company integration still blocked.

- 2026-12-13: Added functional two-file Step 0 academic interface; preserved historical implementations and datasets; external SQL and validation artifacts still required.
