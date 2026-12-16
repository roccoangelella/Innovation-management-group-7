# Step 3 — contemporary scoring, 16 December 2026 (Frozen for Step 4)

**Release scope:** provisional model-positive PI applicant lineages, published by `2025-12-31`; not current patent title or acquisition availability. The independently reviewed historical CORE/extended release is retained unchanged. The regenerated extracts reproduce the original 7,102-family corpus, but do not recover its private manual/AI relevance ledger.

## Results
4,475 published PI families with earliest priority 2010–2025; **71 scored lineages** (**25 rankable**: 22 `FOUR_INDICATORS`, 3 `PROVISIONAL`; **46 `INSUFFICIENT_EVIDENCE`** with blank score/rank and retained bounds); **48 shortlisted** and **47 handoff candidates** in `quadrant_candidates.csv` after excluding historical-only Aldebaran. Zero rank ties occur among the 25 rankable lineages. The roster includes all eligible observed companies with at least five families and predeclared watchlist brands with at least one family (three sparse watchlist portfolios are flagged).

- **Identity evidence:** 23 scored lineages have `identity_status = LEGAL_FORM_ONLY` (all recent 2023–2025 Chinese `Co., Ltd.` filings where PATSTAT `psn_sector` harmonization lags; retaining them avoids blinding the analysis to recent startups such as Agibot, Noetix, and EngineAI).
- **Entity type:** 64 scored lineages are tagged `CORPORATE` and **7** are explicitly tagged `INSTITUTE_OR_CENTER` (5 `INSTITUTE` names — ATR International, JITRI IIMT, CETC No. 21 Shanghai Micro Motor Research Institute, CSGC Institute of Automation, Jiangsu Wisdom Works Technology Research Institute — plus the two incorporated national/local humanoid innovation centers: `BEIJING RENXING ROBOT INNOVATION CENTER` and `RENXING ROBOT SHANGHAI`). All 7 are legally incorporated (`Co., Ltd.` / *Kabushiki Kaisha*) or PATSTAT-tagged `COMPANY` and remain in the sector distribution, while `entity_type` lets Step 4/5 filter them out of M&A acquisition targets and keep them as partnership/ecosystem benchmarks.

## Entity Resolution & Group-Level Boundary Policy (Frozen)
Canonical firm labels and `lineage_id` keys are **frozen as of this 16 December 2026 release** (all 71 existing `lineage_id` values are preserved unchanged for Step 4).

1. **Unit of analysis:** Operating-entity / brand lineage, **not** conglomerate parent roll-ups. PATSTAT does not establish blanket parent-subsidiary patent title transfer, and M&A/partnership screening evaluates actionable operating units.
2. **Merged:**
   - Normalized legal-form variants via stemmed PSN and stemmed HAN matching (`SONY GROUP CORP` and `SONY GROUP CORPORATION` both resolve consistently to `SONY CORPORATION`, resolving the HAN-stem split; Sony Corporation has 4 observed families, below the >=5 scoring threshold).
   - Documented same-entity legal renames or official bilingual/pinyin equivalents: `ALDEBARAN ROBOTICS` / `SOFTBANK ROBOTICS EUROPE` -> `ALDEBARAN`; `SHANGHAI KEPLER EXPLORATION ROBOT` -> `SHANGHAI KEPLER ROBOT` (CN118906050A); `HANGZHOU YUSHU TECHNOLOGY` -> `UNITREE ROBOTICS`; `HUMANOID ROBOT (SHANGHAI) CO., LTD.` -> `RENXING ROBOT SHANGHAI` (verified same legal entity, `人形机器人（上海）有限公司`, appearing on CN vs. PCT filings of the same DOCDB family `94568590`).
   - Dedicated single-brand humanoid operating arms in `GROUPS` (`UBTECH ROBOTICS` incl. `SHENZHEN YOUSHIJIE ROBOT` per CN107953360A; `XIAOMI` / `BEIJING XIAOMI ROBOT TECHNOLOGY`; `ZHUJI POWER (LIMX DYNAMICS)`; `FOURIER INTELLIGENCE`).
   - Documented family-specific transfers only: two Fourier Power Beijing families (`87674064`, `87620627`; CN116605329A, CN116619361B).
3. **Kept separate:**
   - Distinct operating subsidiaries, affiliates, and sister divisions without blanket title transfer: `GOOGLE` (7) / `X DEVELOPMENT` (3) / `SCHAFT` (1); `HYUNDAI MOTOR COMPANY` (11) / `HYUNDAI ROTEM COMPANY` (2) / `BOSTON DYNAMICS` (14); `SONY CORPORATION` (4) / `SONY INTERACTIVE ENTERTAINMENT` (2, 1 overlapping family with Sony Corp.); `SOFTBANK GROUP CORPORATION` (15) / `ALDEBARAN` (26).
   - Generic Chinese keyword **"Renxing"** (`人形`, pinyin for "humanoid"): the distinct regional Renxing entities (Beijing, Shanghai, Chengdu, Zhejiang, Nanjing, Sichuan, Jiangsu) are separate legal entities sharing zero families and are never merged by keyword alone.
4. **Quarantine:** `UNION BROTHER MACHINERY` (11 families, 9 overlapping UBTECH) is excluded as an independent company; its families remain in the 4,475-family reference population.

## Method
- **Volume:** unique firm-family links / all 4,475 reference families; full counting for co-applicants.
- **Influence:** one-year fixed citation exposure from first publication; fractional IPC subclass/year means, year fallback for fewer than 10 families; require >=5 observed families and 80% coverage.
- **Success:** proportion of known grant outcomes among national/regional kind-A applications filed >=5 years before cutoff, with >=5 families and 80% known application outcomes.
- **Globalization:** distinct non-WO offices within 3 years after first publication, including only families with full exposure; >=5 families and 80% coverage.
- **Scoring & eligibility:** Each observed indicator becomes an average-tie percentile across firms with an observed value (0–100). `present_score` = equal-weight mean of four percentiles (midpoint 50 for one missing indicator) **only when `metrics_observed >= 3`** (`FOUR_INDICATORS` or `PROVISIONAL`). Firms with `<3` observed indicators (`INSUFFICIENT_EVIDENCE`, 46 firms) receive blank `present_score` and `present_rank`, retaining conditional identification bounds (`present_lower`/`present_upper` with missing = 0/100; not confidence intervals).
- **Shortlist & deterministic ordering:** Inclusive top-20 tie rule (`keep='all'`) on both `n_families` and `families_2023_2025`, plus `families_2010_2020 >= 5` and the predeclared watchlist. All 5 firms tied at 7 recent families (ranks 18–22) are shortlisted; `lineage_id` hashes are **never** used to break shortlist ties or sort tables (sorted by `present_rank` asc, `volume` desc, `firm` asc).

## Reproduce
From repository root, privately restore the three ZIPs (or run `python src/step3_regenerate.py --edition "2026 Autumn" --last-year 2025` in authenticated TIP, using the actual edition). Then:
```bash
pip install -r requirements-step3.txt
python src/step3_present_value.py data/step3_local.zip data/step3_local_supplement.zip data/step3_local_review.zip outputs/step3_remediated
python -m unittest discover -s tests -p test_step3_present_value.py -v
```
All 21 export tables verified against manifest checksums and row counts. Two full PROD runs yielded seven byte-identical output files; 14 actual-data checks and 8 unit tests passed.

## Step 4/5 Handoff
Join on frozen `lineage_id` (not ad hoc spelling). `quadrant_candidates.csv` contains 47 candidates (historical-only Aldebaran excluded), including `identity_status` and `entity_type`, with `future_score` blank and `quadrant_ready=False` until Step 4 integration. Use `entity_type = CORPORATE` for commercial M&A target screening and retain `INSTITUTE_OR_CENTER` entities as partnership/ecosystem benchmarks. Mark `INSUFFICIENT_EVIDENCE` and plot score bounds rather than definitively classifying intervals crossing the threshold.

## Evidence
- Course kickoff, pp. 9, 13–15, 18; Hall, Jaffe & Trajtenberg (2001), doi:10.3386/w8498; Squicciarini et al. (2013), doi:10.1787/5k4522wkw1r8-en.
- Name-change / transfer / identity records: CN118906050A (Kepler), CN107953360A & HKEX 2023-12-29 (UBTECH/Youshijie), CN116605329A & CN116619361B (Fourier Power transfers), DOCDB family `94568590` (Renxing / Humanoid Robot Shanghai), Sony Group Corp. April 2021 legal rename.
