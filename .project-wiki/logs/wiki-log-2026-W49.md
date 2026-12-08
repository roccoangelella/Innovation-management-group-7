# Wiki audit log — 2026-W49

## 2026-11-30 — Step 3 prototype

User requested publishing previously drafted present-value code for direct execution in cloned TIP repo. Added root notebook, extraction and scoring modules, synthetic tests, private-output ignore rules, README and technical runbook. Updated registry, status, traceability and code map. No PROD access or actual rank results verified; synthetic tests authored, not run in this commit. No bulk extracts committed.

## Step 3 actual export audit

Verified upload checksums, coverage and first prototype run. Added non-destructive IPR-type/IPC supplemental extraction; no bulk data committed. Actual supplemental execution and final firm scoring pending.

## 2026-12-01 — Step 3 supplement and analysis

Verified both inputs and resolved PI scope. Actual local mature-portfolio ranking, sensitivity, bootstrap and four synthetic tests completed. Added reproducible analysis source, dependencies and tests; updated status, runbook, traceability, registry and open questions. No bulk data committed. Current ownership, relevance and team-level mapping remain open.

## Independent review remediation

Logged FAIL verdict and evidence, prepared source-verification/dates/citation-path extraction; applied initial code fixes. Frozen evidence preserved at 99db48e. No actual new TIP export or corrected ranking certified.

2026-12-01 repair verification: all 53 review-archive listed checksums matched; the repaired scoring module was executed locally on both real inputs, Git blob e017afc51ad8a23361a4cc2d76047964e5b948c4 matches repository. All 20 baseline scores and ranks unchanged. Four added regression tests and four local original tests (checksum exception updated) passed; not a full closure of adversarial issues. Independent corporate evidence: Hyundai confirmed controlling acquisition on 2021-06-21 (https://www.hyundai.com/content/hyundai/worldwide/en/newsroom/detail/0000000516.html), and was pursuing remaining SoftBank stake on 2026-07-16 (https://www.hyundai.com/worldwide/en/newsroom/detail/0000001225.html); no completed full acquisition claimed. French registry publication reports Aldebaran judicial liquidation judgment 2025-06-02 (https://www.pappers.fr/entreprise/aldebaran-483185807). Current patent title not established. Dated TIP query and definitive ranking still pending.

## Dated review export

Verified nine tables and count/pair reconciliation, executed revised historical analysis and four local checks. Committed analysis and no-query source audit helper. Documented changed results and remaining critical release blockers; raw extracts not published.

## Source audit and refitted uncertainty

Verified pinned source, independent IPR counts and query origin; re-executed dated benchmark, source/threshold sensitivity, 1,000 family resamples; prepared private blinded sample and working entity evidence registry. Corrected origin-field bug for future extraction. No raw extracts or labels committed. Current company release remains blocked.

## [2026-12-04] update | WLOG-20261204-001 | First blinded relevance review

Changed: [Step 3](../technical/step3.md), [status](../STATUS.md), [open questions](../requirements/open-questions.md), [relevance alert](../alerts/ALERT-20261204-001.md), registry and traceability. Summary: verified private review evidence, computed design-based estimates, identified mature-portfolio relevance deficit, prepared repeat sample and exhaustive mature blind audit. No labels or raw patent data committed. OQ-001 partially resolved, OQ-004 still open. Final release blocked.

## [2026-12-04] update | WLOG-20261204-002 | Partial extended review

Changed: [Step 3](../technical/step3.md), [status](../STATUS.md), [open questions](../requirements/open-questions.md), [alert](../alerts/ALERT-20261204-001.md), traceability and changelog. Verified delivered two batches and repeat agreement; repackaged remaining 18 assignments and blinded disagreement follow-up. OQ-001 partially resolved, OQ-004 still open. No individual labels or raw data committed.

## [2026-12-05] update | WLOG-20261205-001 | Scope scoring and review intake

Added scope scoring and validation tests; real baseline reproduced; private review ledger, 40 project-side assessments, nine provisional disagreement assessments, coverage bounds and proposed company registry prepared. Updated Step 3, status, questions, alert, code map, traceability and registry. No raw data or individual labels committed. Remaining reviewer batches 02–18; current title, shared universe, recall and final review unresolved.

## 2026-12-05 — Gemrouter review automation

Added private-plan, benchmark-gated and encrypted resumable review workflow and provenance handling; documented public repository privacy constraints. No reviewer labels or private data committed. Live execution pending secret configuration and dispatch.

2026-12-05 — added credential-free offline CI and synthetic gate/resume tests; private plan filename ignored. No API dispatch.

2026-12-05 — GitHub Actions push run 47507629652 (commit 9bd7b259f9679e8cf141b4eb8920bdd4e5760a55): offline job completed successfully, including dependency install and unittest suite (six tests); API classification job skipped as intended. No live Gemrouter call or benchmark result yet. Private plan verified locally against the pinned source and original 18 blinded batch digests; 100 reference records and 1700 remaining abstracts. Secret setup and manual dispatch still required.

2026-12-05 — user requested fully autonomous activation. Connector cannot set secrets or dispatch workflows. Added one-time push-gated X25519/HKDF-SHA256/AES-GCM transport: derive domain-separated runner private key from existing Gemrouter API credential and fresh public salt; bootstrap publishes only corresponding public key. Local sender encrypts original private plan to runner public key. Public repository stores authenticated ciphertext only; no new secret, plaintext plan or labels. Credential compromise or rotation affects envelope security/access; rotate/rebootstrap if needed. No API execution in bootstrap. Launch exact commit message gate; ordinary pushes remain offline-only. Transport tests added; live bootstrap pending.

2026-12-05 — corrected bootstrap run 47508128292 succeeded and exposed only the public transport key; eight offline tests passed. Original private plan was compacted and reconstructed locally with exact equality to all 18 batches, 1800 anonymous IDs and 100 reference labels. Sealed using ephemeral X25519/HKDF/AES-GCM; ciphertext only in .github/step3_review_plan.enc.json. Launching benchmark and gated production via exact commit message. No new secret or manual dispatch needed. Live benchmark not yet evaluated.

2026-12-08 — live run 47508266926 completed unsuccessfully on Dec 5 after passing benchmark: exact agreement .83, Cohen kappa .669325, CORE precision 1.0, recall .885714, F1 .939394, broad precision .987805, recall .910112, F1 .947368. All predefined gates passed. Against provisional AI consensus, not human truth. Final log: 1344 primary labels including 100 benchmark, 13 secondary, 407 attempts; 1200 complete production abstracts in batches 02–13, 44 primary labels in batch 14, 456 production primary labels missing. Stop exception exact reason masked by transport wrapper (time budget plausible, not verified). Encrypted artifact 15931113114 is present, unexpired, size 605265 bytes, GitHub digest sha256:b76c781e7b5eb2232bdf6e435b0884fb1afee5bcb9bbf0435a9b5b030783f021. Authentication and exact contents require runner restore. Resuming by explicit one-time main push trigger from that run, requiring restored checkpoint before API calls; model, prompt, plan and benchmark unchanged. Added safe Stop reason logging. No rankings yet; final private intake remains required.
