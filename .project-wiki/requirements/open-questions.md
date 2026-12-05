---
id: OPEN-QUESTIONS
type: note
status: active
title: Open Questions
created: '2026-10-29'
updated: '2026-10-31'
tags: []
related: []
source_paths: []
confidence: confirmed
---

# Open questions — 2026-10-31

- **OQ-001 (still open; partially implemented):** Which decision-model definition/prompt, acceptance threshold and evaluation procedure deliver defensible precision and recall? The FP16 Decider Flash Kaggle pilot has completed 100 English-family predictions on one T4; the negative-only evaluator is implemented. No confirmed positive cases exist, so positive-class behavior and threshold calibration are unverified. The independently provided AI-assisted labels for the 100 original-English random families contain 98 negatives, zero confirmed positives and 2 unresolved. A separately created 50/50 positive-enriched English challenge set with AI-authored provisional annotations is now available as one combined file `samples/humanoid_challenge_100/challenge_100_labeled.csv`, but it is not human-adjudicated or a representative prevalence sample. First FP16 Decider Flash inference on this challenge is now verified: 100 predictions, TP=50, TN=50, FP=FN=0 against AI-authored reference labels at threshold 0.5, with input hash matched. This is a development result, not independent human-ground-truth validity or representative deployment precision. Independent annotation verification and a distinct held-out calibration/test plan remain required before choosing a production threshold. A 2026-10-30 leakage/difficulty audit confirmed no direct label forwarding in the reviewed code, but found that a two-keyword baseline reaches 90% accuracy on the curated 50/50 benchmark; class selection and label dependence on humanoid terminology limit its discriminative validity. The earlier upload `predictions (1).csv` was from the random pilot, but a subsequent upload `predictions (2).csv` is conclusively from the challenge (input SHA matches). The 90/10 multilingual stratified benchmark remains separate. A distinct additional 40/60 `samples/humanoid_semantic_holdout_100/` dataset now removes overt humanoid terms but scores 81–86% using simple biped-related heuristics; it is still a purposive AI-provisional stress test. The precise boundary between humanoid-specific inventions and merely biped-compatible task inventions requires adjudication before treating model false negatives as errors. A third 40/60 implicit-bipedal test has now been constructed (see `samples/semantic_challenge_100/`), but its labeling definition is broader than the current strict prompt and a basic biped/non-exoskeleton keyword rule reaches 94% accuracy. Decide the intended relevance policy, independently adjudicate labels, then compare without tuning on the test set. **New 2026-10-31 evidence (still open):** The distinct 40/60 keyword-blind semantic holdout was run at 0.5: 38 TP / 56 TN / 4 FP / 2 FN relative to AI-provisional labels (94% accuracy, 95% recall, 90.48% precision), with six category-concentrated disagreements (nonhuman biped vs whole-body control). These results narrow the next work to adjudicating those cases and aligning task-oriented positives with the current strict humanoid-link criterion; they do not establish deployment-valid prevalence precision or threshold calibration.
- **OQ-002 (open):** The kickoff requires earliest *priority* year; `src/sql_queries.py` currently computes minimum `earliest_filing_year`. Correct before longitudinal analysis?
- **OQ-003 (open):** Has the private model endpoint demonstrated full-batch translation coverage and acceptable domain translation fidelity? Implementation and offline tests exist, but live evaluation is not established here.
- **OQ-004 (open):** What applicant name harmonization, future-value methodology, historical time split, and outcome baselines will be used?


2026-11-25 reconciliation: OQ-002 partially resolved in design: professor Tutorial 0/02 explicitly uses minimum TLS201 earliest_filing_year across PI family applications as the earliest-priority convention; new export implements that convention. Actual PROD output and historical derivation remain to be checked. OQ-001 still open; Step 1 preview is not a representative validation. OQ-004 remains open for later scoring. See [Step 1 plan](../implementation/step1-plan.md).

## Step 3 integration — 2026-12-01

The earlier missing-family and CPC coverage questions are resolved for the observed PI scope: see [Step 3 runbook](../technical/step3.md). Remaining open: reconcile provisional applicant-lineage IDs with the Step 2 and future-score team, and verify current ownership/assignee and relevance before using the ranking for a deal recommendation. No missing present score should be assigned zero.

## Adversarial review gate — 2026-12-01

OQ-001 and OQ-004 remain open. No current company ranking/target recommendation until relevance and source scope, dated citation evidence, dated entity/ownership registry, and common quadrant universe are reconciled. Independent reviewer verdict FAIL.

2026-12-01: pinned source byte/ID verification reported in TIP; origin export bug identified (source_query vs query_origin). New source audit helper needs actual pinned CSV. C01 and C02 remain open; historical dated benchmark is not an acquisition ranking.

2026-12-01: pinned source/origin reconciliation complete except six unmatched original-query IDs. C02 relevance and C01 current legal title/viability remain open; blinded stratified 100-family sample prepared, no independent labels yet. See [Step 3](../technical/step3.md).

2026-12-04: OQ-001 partially resolved: first AI-assisted blinded stratified sample gives core relevance 71.06% overall and 51.90% mature; independent agreement, complete mature labels, recall evidence and adjudication still open. See [relevance alert](../alerts/ALERT-20261204-001.md). OQ-004 remains open for shared current-company universe and ownership.

2026-12-04: OQ-001 partially resolved further: independent AI-assisted repeat agreement 91% (kappa .809); 9 disagreements pending adjudication. Extended mature census only 150/1890 reviewed, 1740 pending. OQ-004 unchanged. See [Step 3 audit](../technical/step3.md).

2026-12-05: OQ-001 still open. 190 mature families have provisional labels (150 externally reviewed and 40 project-side), 1700 missing; nine provisional majority decisions, not independent gold adjudication. OQ-004 remains open, proposed cross-step registry not accepted by Step 4 and patent title unverified.

2026-12-05: automated Gemrouter assessment authorized; quality gate and public-repo encryption added. No production labels yet; OQ-001 and OQ-004 remain open.
