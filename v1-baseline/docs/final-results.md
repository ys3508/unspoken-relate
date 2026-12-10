# Unspoken — final results (evaluation-v1, one-time holdout evaluation)

**The run.**
- **Command:** `scripts/evaluate_final.py --authorize-holdout`, run once.
- **Commit:** `5771592`, tag `evaluation-v1`.
- **When:** 2026-12-03 10:32–10:33.
- **Repeats:** none.

**Execution log** (`data/final/execution_log.jsonl`): `started` → `input_hashes` (SHA-256 of every holdout input file) → `completed`.

**Outputs.**
- `data/final/holdout/results_studyA.json`
- `data/final/holdout/results_studyB.json`
- `per_instance_*.csv`, with salted-hash IDs
- console output in `data/final/holdout_run_stdout.txt`

Every number below was copied from those files. There are no new analyses, re-thresholding or model changes after the results. The only interpretation added is in §6, and it is labelled.

**Not done:** the LLM comparison. **The owner has not run it, so it is reported as incomplete** (§5).

**Update, 2026-12-03 11:45:** the owner has since run the holdout LLM comparison once, from a worktree at `evaluation-v1`. Its results are in §5.1. Everything else in this report is unchanged.

**Update, 2026-12-03 12:00:** under `docs/protocol-amendment-5.md`, the holdout LLM comparison was extended to the full primary holdout (460 activities). §5.1 now shows development, the prespecified 302-activity result (primary) and the 460-activity extension.

**Development figures** come from:
- Study A: Phase 2c, A2.a cross-fitted CV, `docs/phase2c-report.md`;
- Study B: Phase 2e, `docs/phase2e-report.md`.

They are out-of-fold estimates from slightly different models (inner cross-fitted models, not the five fold models), so they are a reference point, not an exact replication target.

---

## 1. Study A — online error detection, tasks 1–8

**Holdout Option A, primary population:** 133 error-positive and 327 error-free activities, 74 persons.

### 1.1 Primary endpoint (headline M0, frozen selection rule)

| | Development | **Holdout** |
|---|---|---|
| M0 sensitivity at 10 unmatched alerts / 100 | 0.170 [0.125, 0.215] | **0.248 [0.175, 0.322]** |
| Achieved unmatched alerts / 100 | 9.6 | **8.0 [5.0, 11.3]** |
| Early-alert share | 0.040 | 0.030 |
| Missed share | 0.789 | 0.722 |
| Median detection delay (s) | 324 | 396 |

### 1.2 All methods (holdout; development in brackets)

Each cell is sensitivity / achieved alerts per 100.

| Method | Budget 5 | Budget 10 | Budget 20 | Early @10 | Missed @10 |
|---|---|---|---|---|---|
| **M0** | 0.203 / 4.9 (0.124 / 5.7) | **0.248 / 8.0** (0.170 / 9.6) | 0.316 / 17.4 (0.245 / 19.5) | 0.030 | 0.722 |
| M1 | 0.226 / 4.9 (0.130 / 4.0) | 0.293 / 7.3 (0.189 / 8.8) | 0.323 / 17.4 (0.257 / 19.4) | 0.068 | 0.639 |
| M2 | 0.188 / 5.2 (0.130 / 4.9) | 0.218 / 10.7 (0.198 / 11.3) | 0.331 / 20.2 (0.291 / 20.4) | 0.120 | 0.662 |
| M3 | 0.090 / 4.3 (0.124 / 5.1) | 0.195 / 8.9 (0.170 / 11.0) | 0.301 / 18.7 (0.241 / 21.0) | 0.165 | 0.639 |
| M4 | 0.090 / 4.0 (0.105 / 4.8) | 0.180 / 8.0 (0.158 / 9.9) | 0.286 / 20.5 (0.232 / 19.7) | 0.180 | 0.639 |
| M5 | 0.165 / 6.4 (0.139 / 5.2) | 0.256 / 12.5 (0.220 / 10.1) | 0.308 / 20.8 (0.276 / 20.1) | 0.113 | 0.632 |
| M5-no-time | 0.143 / 7.0 (0.105 / 4.3) | 0.203 / 9.8 (0.161 / 9.6) | 0.233 / 17.7 (0.204 / 19.2) | 0.173 | 0.624 |
| OC | 0.053 / 4.3 (0.043 / 5.6) | 0.165 / 8.3 (0.087 / 11.8) | 0.211 / 15.9 (0.189 / 20.5) | 0.045 | 0.789 |

**Holdout 95% CIs for sensitivity at 10:**

| Method | CI |
|---|---|
| M1 | [0.230, 0.352] |
| M2 | [0.130, 0.314] |
| M3 | [0.134, 0.257] |
| M4 | [0.120, 0.248] |
| M5 | [0.184, 0.331] |
| M5-no-time | [0.140, 0.272] |
| OC | [0.097, 0.237] |

**Achieved burden at 10 ranges from 7.3 to 12.5 per 100.** M5 overshoots by 2.5 and M2 by 0.7. These are reported, not corrected.

**Unable-fold check:** none. Every Study A fold model can alert at budgets 5, 10 and 20, so no restriction applies.

### 1.3 Time-to-detection (holdout, budget 10, share of all 133 positives detected post-onset within s)

| Method | F(30) | F(60) | F(120) | F(300) |
|---|---|---|---|---|
| M0 | 0.023 | 0.030 | 0.068 | 0.113 |
| M1 | 0.015 | 0.030 | 0.068 | 0.143 |
| M2 | 0.030 | 0.060 | 0.113 | 0.173 |
| M3 | 0.038 | 0.053 | 0.083 | 0.135 |
| M4 | 0.030 | 0.038 | 0.075 | 0.135 |
| M5 | 0.038 | 0.060 | 0.105 | 0.150 |
| M5-no-time | 0.060 | 0.075 | 0.113 | 0.158 |
| OC | 0.030 | 0.045 | 0.090 | 0.128 |

### 1.4 Prespecified sensitivity analyses (holdout, budget 10, sensitivity / alerts per 100)

| Analysis | Positives / error-free / persons | M0 [CI] | M1 | M2 | M3 |
|---|---|---|---|---|---|
| Primary (Option A) | 133 / 327 / 74 | 0.248 [0.175, 0.322] / 8.0 | 0.293 / 7.3 | 0.218 / 10.7 | 0.195 / 8.9 |
| Option B (exposed instances removed) | 43 / 327 / 74 | 0.279 [0.146, 0.435] | 0.233 | 0.233 | 0.140 |
| Variant (a), experimenter-event onsets excluded | 118 / 327 / 74 | 0.195 [0.135, 0.257] | 0.220 | 0.169 | 0.186 |
| Variant (b), onsets before first tick excluded | 120 / 327 / 74 | 0.258 [0.186, 0.331] | 0.325 | 0.217 | 0.208 |
| All participants (codes 8–9 included) | 163 / 327 / 85 | 0.227 [0.158, 0.294] | 0.270 | 0.202 | 0.196 |

Option B keeps only 43 positives, because the pre-split filename listings exposed many holdout error activities (protocol-v1 §3.1). Its CI is wide.

**Robustness** (protocol-v1 §7; frozen models and thresholds; sensitivity / alerts per 100 at 10):

| Variant | M0 | M2 | M3 |
|---|---|---|---|
| None | 0.248 / 8.0 | 0.218 / 10.7 | 0.195 / 8.9 |
| Drop I/SS | 0.248 / 8.0 | 0.233 / 11.0 | 0.195 / 8.6 |
| Drop D | 0.248 / 8.0 | 0.226 / 9.8 | 0.158 / 7.6 |
| Drop P/A | 0.248 / 8.0 | 0.271 / 14.4 | 0.165 / 7.0 |
| Drop MA | 0.248 / 8.0 | 0.218 / 10.7 | 0.195 / 8.9 |
| Delete 10% of events | 0.248 / 8.0 | 0.233 / 8.9 | 0.165 / 7.6 |
| Delete 30% of events | 0.248 / 8.0 | 0.195 / 6.1 | 0.143 / 6.4 |

M0 uses no sensor event, so it is unchanged by construction.

### 1.5 S1 (timeliness) — **not supported**

**Hypothesis:** F(60), M3 − M1, at 10/100.

| | Value |
|---|---|
| Holdout | **+0.023 [−0.022, 0.067]**. M3 0.053 vs M1 0.030 |
| Shown with it | M3: 8.9 alerts/100, sensitivity 0.195, early 0.165. M1: 7.3 alerts/100, sensitivity 0.293, early 0.068 |
| Development | M3 0.080 vs M1 0.031 under A2.a, no paired CI; dry run +0.037 [0.003, 0.073]; A1.a CV +0.025 [−0.012, 0.064] |
| Descriptive, holdout | F(30) 0.038 vs 0.015; F(120) 0.083 vs 0.068; F(300) 0.135 vs 0.143 |

**The point estimate favours M3, but the CI includes 0. M3 also misses more errors overall.**

### 1.6 S2 (retrospective review) — **not supported against either baseline**

**Hypothesis:** M2's final score, on finished activities. Holdout: 460 activities, 133 error-positive, 74 persons (46 with both classes).

| Score | Holdout AUROC [CI] | AUPRC | Top-10% recall / precision | Top-20% recall / precision |
|---|---|---|---|---|
| Random | 0.469 [0.411, 0.532] | 0.281 | | |
| Duration alone | 0.661 [0.611, 0.710] | 0.511 | | |
| Task prior | 0.733 [0.690, 0.772] | 0.520 | 0.241 / 0.696 | 0.383 / 0.554 |
| **Task + full duration** | **0.760 [0.723, 0.794]** | 0.564 | 0.233 / 0.674 | 0.414 / 0.598 |
| **M2 final** | **0.742 [0.692, 0.793]** | 0.573 | 0.256 / 0.739 | 0.406 / 0.587 |
| M0 final | 0.592 [0.512, 0.664] | 0.430 | | |
| M1 final | 0.729 [0.681, 0.773] | 0.546 | | |
| M3 final | 0.756 [0.712, 0.802] | 0.523 | | |
| M4 final | 0.758 [0.714, 0.802] | 0.543 | | |
| M5 final | 0.675 [0.614, 0.739] | 0.493 | | |
| M5-no-time final | 0.663 [0.604, 0.717] | 0.488 | | |
| OC final | 0.647 [0.589, 0.705] | 0.399 | | |

**Paired differences:**

| Comparison | Holdout | Development |
|---|---|---|
| M2 − task prior, AUROC | **+0.009 [−0.043, 0.058]** | +0.068 [0.033, 0.102] |
| M2 − task prior, AUPRC | +0.054 [−0.024, 0.129] | |
| M2 − task + duration, AUROC | **−0.018 [−0.068, 0.034]** | +0.038 [−0.003, 0.081] |
| M2 − task + duration, AUPRC | +0.009 [−0.062, 0.082] | |

The development advantage over the task prior **did not replicate**.

**Within person** (46 persons with both classes; top-ranked activity hit rate, chance 0.40):

| Score | Hit rate | Mean within-person AUROC |
|---|---|---|
| Task prior | 0.76 | 0.76 |
| Task + duration | 0.74 | 0.77 |
| M2 | 0.68 | 0.70 |

### 1.7 Error rate by review band (holdout, rank within the holdout set; descriptive)

| Band | Task + full duration: n, error rate [CI] | M2 final: n, error rate [CI] |
|---|---|---|
| Review first (top 10%) | 46, **0.65** [0.50, 0.78] | 46, 0.74 [0.60, 0.86] |
| Review next (next 20%) | 92, 0.43 [0.33, 0.53] | 92, 0.43 [0.33, 0.54] |
| Routine (rest) | 322, 0.20 [0.15, 0.24] | 322, 0.18 [0.14, 0.23] |

The holdout base rate is 0.29.

### 1.8 By task and diagnosis group (holdout, budget 10, descriptive)

Only tasks 4 and 8 meet the subgroup minimum.

| Task | Positives / error-free | M0 | M1 | M2 | M3 | M0 alerts/100 |
|---|---|---|---|---|---|---|
| 4 (DVD) | 26 / 31 | 0.46 | 0.69 | 0.42 | 0.46 | 16.1 |
| 8 (outfit) | 22 / 34 | 0.09 | 0.00 | 0.05 | 0.00 | 8.8 |
| Others | 3–31 positives | counts only (`results_studyA.json`) | | | | |

| Diagnosis group (both reportable) | M0 | M1 | M2 |
|---|---|---|---|
| Codes 1–2 | 0.43 / 8.3 | 0.38 / 8.3 | 0.33 / 11.7 |
| Others | 0.17 / 7.9 | 0.26 / 7.1 | 0.17 / 10.5 |

---

## 2. Study B — anticipating the first experimenter-issued prompt, CA tasks 9, 11, 12, 13, 14, 16

**Holdout cohort.**
- 116 participants listed; 4 Q1-quarantined; 106 with data; **66 sessions with prompt-system events.**
- Eligible: **266 activities, 49 persons: 54 prompted, 212 unprompted.** 4,965 ticks, 141 positive.

**Exclusions:**

| Reason | Count |
|---|---|
| No prompt-system events in session | 291 |
| Diagnosis codes 8–9 | 119 |
| Task failed coverage rule | 94 |
| Missing or repeated boundary token | 10 |

### 2.1 Primary endpoint and secondary metrics

**Headline: P1**, chosen by the frozen rule.

| | Development | **Holdout** |
|---|---|---|
| P1 anticipation sensitivity at 10/100 | 0.201 [0.142, 0.264] | **0.167 [0.075, 0.273]** (9 of 54) |
| Achieved unmatched alerts / 100 | 7.7 | **9.0 [6.1, 11.8]** |
| Early / missed share | 0.11 / 0.69 | 0.09 / 0.74 |
| Lead time, median (IQR) | 16 s (9–21) | 22 s (18–27) |
| Sensitivity with lead ≥ 5 s / ≥ 10 s | 0.174 / 0.134 | 0.167 / 0.148 |
| Hits within 60 s / 120 s (descriptive) | 0.28 / 0.31 | 0.24 / 0.26 |

**Study B's headline mostly reflects task 9.** All 9 P1 hits are in task 9, which has 20 prompted activities on the holdout. P1 sensitivity in task 9 is 0.45 (9 of 20). Every other task is 0 of 34. P1 and P0 give identical results: in effect, "alert at 10 s in task 9".

**All methods, holdout (development in brackets).** Each cell is sensitivity / achieved alerts per 100.

| Method | Budget 5 | Budget 10 [CI] | Budget 20 |
|---|---|---|---|
| P0 | 0.000 / 0.0 | 0.167 [0.075, 0.273] / 9.0 (0.188 / 6.6) | 0.222 / 10.8 |
| **P1** | 0.000 / 0.0 | **0.167 [0.075, 0.273] / 9.0** (0.201 / 7.7) | 0.259 / 21.2 |
| P2 | 0.148 / 6.6 | 0.241 [0.136, 0.359] / 12.3 (0.248 / 10.4) | 0.241 / 23.6 |
| P3 | 0.148 / 6.1 | 0.185 [0.088, 0.300] / 11.3 (0.174 / 10.6) | 0.241 / 24.1 |

**At budget 5, P0 and P1 cannot alert in any fold.** Ties in task-level scores cause this. Budget-5 comparisons with them are not interpretable.

### 2.2 Paired comparisons against P1, full and restricted analyses (prespecified)

**Restricted analysis:** excludes participants assigned to fold 1, where P0 and P1 cannot alert at budget 10. That leaves 222 activities from 41 persons; the same population is used for every method.

| Comparison, sensitivity at 10 | Full analysis | Restricted analysis | Development (full) |
|---|---|---|---|
| P2 − P1 | +0.074 [−0.000, 0.167] | +0.042 [−0.030, 0.130] | +0.047 [−0.007, 0.104] |
| P3 − P1 | +0.019 [−0.096, 0.137] | −0.062 [−0.161, 0.023] | −0.027 [−0.101, 0.042] |

**Achieved alerts / 100 at 10:**

| Method | Full | Restricted |
|---|---|---|
| P1 | 9.0 | 10.9 [8.0, 14.0] |
| P2 | 12.3 | 12.6 [8.2, 17.9] |
| P3 | 11.3 | 13.2 [8.4, 18.6] |

**Restricted sensitivity at 10:**

| Method | Sensitivity [CI] |
|---|---|
| P1 | 0.188 [0.083, 0.316] |
| P2 | 0.229 [0.114, 0.364] |
| P3 | 0.125 [0.042, 0.227] |

**At budget 20:**

| Comparison | Full | Restricted |
|---|---|---|
| P2 − P1 | −0.019 [−0.083, 0.044] | −0.021 [−0.094, 0.051] |
| P3 − P1 | −0.019 [−0.096, 0.067] | −0.021 [−0.111, 0.075] |

**Rule: no advantage of P2 or P3 over P1 is claimed.** Neither CI excludes 0 in either analysis. P2's positive point estimate also comes with 3.3 more alerts per 100 than P1.

### 2.3 Tick-level discrimination (unit: one 10-s tick; label "first prompt within 30 s")

| Method | Holdout AUROC [CI] | AUPRC [CI] |
|---|---|---|
| P0 | 0.770 [0.687, 0.851] | 0.138 [0.083, 0.225] |
| P1 | 0.751 [0.675, 0.835] | 0.155 [0.089, 0.254] |
| P2 | 0.766 [0.706, 0.836] | 0.141 [0.089, 0.239] |
| P3 | 0.770 [0.697, 0.842] | 0.165 [0.092, 0.283] |

| Comparison, AUROC | Holdout | Development |
|---|---|---|
| P2 − P1 | +0.015 [−0.028, 0.058] | +0.045 [0.006, 0.081] |
| P3 − P1 | +0.019 [−0.028, 0.063] | +0.034 [−0.003, 0.069] |

The development tick-level gain **did not replicate** with a CI excluding 0.

### 2.4 Control analyses

**(a) Time-matched (prespecified).** 50 cases, 1,319 pairs.

| Method | Holdout AUROC [CI] | Development |
|---|---|---|
| P0 | 0.524 | |
| P1 | 0.506 | |
| P2 | 0.553 [0.461, 0.645] | 0.612 |
| P3 | **0.621 [0.525, 0.715]** | 0.618 |

**Same-scorer pairs** (post-hoc variant from Phase 2e, frozen before the holdout): 49 cases, 277 pairs.

| Method | Holdout AUROC [CI] | Development |
|---|---|---|
| P0 | 0.500 | |
| P1 | 0.500 | |
| P2 | 0.547 [0.437, 0.657] | 0.650 |
| P3 | 0.630 [0.508, 0.735] | 0.651 |

**(b) Within activity.** Is the score at the last tick before the prompt higher than 60 s earlier? 22 activities qualify; 32 were too short. Chance is 0.5.

| Method | Share [CI] |
|---|---|
| P0 | 0.50 |
| P1 | 0.41 [0.24, 0.59] |
| P2 | 0.36 [0.20, 0.53] |
| P3 | 0.50 [0.34, 0.67] |

### 2.5 By task and diagnosis group (holdout, budget 10, descriptive)

Only task 9 meets the subgroup minimum: 20 prompted, 23 unprompted.

| Task 9 | P0/P1 | P2 | P3 |
|---|---|---|---|
| Sensitivity | 0.45 | 0.55 | 0.50 |
| Task-9 unmatched alerts / 100 | 82.6 | 78.3 | 52.2 |

**Tasks 11–16** (2–13 prompted each): P0/P1 0 hits. P2 has 2 of 13 in task 11. P3 has 0.

| Diagnosis group | P1 | P2 | P3 |
|---|---|---|---|
| Codes 1–2 | 0.16 / 5.9 | 0.16 / 5.9 | 0.20 / 11.8 |
| Others | 0.17 / 9.6 | 0.31 / 13.5 | 0.17 / 11.2 |

---

## 3. Deviations and disclosures

1. **Phase 2d aggregate access to holdout CA tasks 9–16 records** (amendment 4, A4.a). The holdout for Study B therefore had an "aggregate feasibility check performed, not used for model fitting".
   - The Phase 2d counts matched this evaluation, e.g. 66 prompt-system sessions.
   - That access informed the choice of the first prompt over escalation. It informed no definition, threshold or model.
2. **Pre-split exposure** (protocol-v1 §3.1, data audit): filename listings and a few score rows. Handled by Option A primary / Option B sensitivity and the Q1 quarantine, as prespecified.
3. **Calibration was revised twice before the holdout:** A1.a, which failed its own acceptance check, then A2.a, which is final. Achieved burdens on holdout range from 7.3 to 12.5 per 100 at the nominal 10 (Study A) and from 9.0 to 12.3 (Study B). These are reported, not corrected.
4. **Study B design issues, disclosed before the holdout:**
   - P0/P1 cannot alert in fold 1 at budget 10, or in any fold at budget 5;
   - the restricted analysis and claim rule were added before evaluation, on the owner's authorisation;
   - the time-matched "exactly 0.5" claim was wrong under cross-fitting; the same-scorer variant was added in Phase 2e.
5. **"Final models" means the five outer-fold models per method** (A2.a), accepted by the owner. The holdout fold assignment was fixed by seed and saved before evaluation (`data/final/holdout_fold_assignment.csv`).
6. **S1 and S2 were added after development results** (amendment 1). They are secondary, with no multiplicity adjustment.
7. **One holdout run, no repeat.** No analysis was added after it. Interpretations in §6 are labelled.

## 4. Development vs holdout, briefly

- **Study A.** Holdout sensitivities at 10/100 are higher than development for most methods: M0 0.248 vs 0.170; M1 0.293 vs 0.189.
  - The burden achieved by M0 and M1 is lower: 8.0 and 7.3.
  - The ordering of methods is not stable. On holdout, M1 is nominally highest; on development, M2/M5 were.
  - The development S2 advantage of M2 over the task prior (+0.068) shrank to +0.009 on holdout.
- **Study B.** Holdout results are close to development in level: P1 0.167 vs 0.201. They are much less precise, with 54 prompted activities.
  - The development tick-level gain of P2 over P1 did not replicate.
  - P3's time-matched signal (about 0.62) did replicate in level; P2's weakened (0.55).

## 5. LLM comparison — incomplete

Neither the development nor the holdout LLM run has been done. The owner-run holdout command is in `docs/final-evaluation-checklist.md` §D. Run it at the `evaluation-v1` tag:

```bash
.venv/bin/python scripts/evaluate_final.py llm --authorize-holdout
```

```bash
.venv/bin/python scripts/evaluate_final.py llm --authorize-holdout --confirm
```

```bash
.venv/bin/python scripts/evaluate_final.py llm-merge --authorize-holdout
```

**Cap:** USD 12. That is the USD 20 total, minus the USD 8 reserved for the unrun development comparison.

**Update, 2026-12-03 (after this report was written):**
- **The development LLM comparison has now been run** by the owner (USD 2.31). The results are in `docs/phase2c-report.md` §5.1.
  - On 199 development activities, no condition beat task + full duration.
  - Knowledge grounding (C − B) gave −0.046 AUROC [−0.114, 0.031].
- **The holdout LLM comparison is still not run and stays reported as incomplete.**
- **Holdout cap:** with the development spend known, `llm_cap()` gives USD 20 − 2.31 = USD 17.69, but only if `data/phase2c/llm_batch.json` is present in the working tree. It is not part of the `evaluation-v1` tag, so after `git checkout evaluation-v1` the file is absent and the script falls back to the conservative USD 12.

### 5.1 LLM comparison: development, primary holdout (302) and holdout extension (460)

**Three populations**

| | Development | **Holdout, prespecified (primary)** | Holdout, extension (amendment 5) |
|---|---|---|---|
| Activities / error-positive / prevalence | 199 / 59 / 0.296 | **302 / 88 / 0.291** | 460 / 133 / 0.289 |
| Persons (with both classes) | 127 (18) | 74 (40) | 74 (46) |
| Top 10% / top 20% | 20 / 40 | 31 / 61 | 46 / 92 |
| Baselines (task prior, task + full duration) | out-of-fold (A2.a) | frozen S2 baselines fitted on all development data, out-of-sample on the holdout | same |
| Run | `msgbatch_01Ade1o4…`, USD 2.31 | `msgbatch_01HTq3rC…` at `evaluation-v1`, USD 3.44, cap USD 12 | the 302 above + `msgbatch_011Tga3d…` (158 new activities) at `evaluation-v1-llm-ext`, USD 1.80 |
| Responses succeeded / parsed | 597 / 597 | 906 / 906 | 906 + 474 / all |

- **All three runs** used model `claude-opus-5-5` and prompt hash `5f7da38c…5705` (frozen), with no parse failures; the frozen drop rule never applied.
- **The 302-activity holdout subset is the prespecified, primary holdout LLM result.**
  - The 460-activity result is a logged extension under `docs/protocol-amendment-5.md`. It was added after the budget cap was removed, and after Claude, though not the owner, had seen the 302-activity results (A5.c).
  - Where the two differ, the 302-activity result governs.
  - The 460 set is the full primary Option A holdout: the same 460 activities as S2 in §1.6.
- **Total project LLM spend:** USD 7.55 (2.31 + 3.44 + 1.80).
- **Development details:** `docs/phase2c-report.md` §5.1, including the condition C unconfirmed steps.

**Table 1. Scores.** Each cell is AUROC [95% CI] / AUPRC [95% CI]. The CIs come from a participant-clustered bootstrap with 2,000 resamples.

| Score | Development (199) | **Holdout primary (302)** | Holdout extension (460) |
|---|---|---|---|
| LLM A (task + duration) | 0.646 [0.562, 0.731] / 0.458 [0.341, 0.577] | **0.644 [0.580, 0.696] / 0.413 [0.299, 0.529]** | 0.644 [0.592, 0.691] / 0.433 [0.336, 0.528] |
| LLM B (raw sensor events) | 0.586 [0.497, 0.667] / 0.390 [0.288, 0.510] | **0.644 [0.571, 0.706] / 0.495 [0.384, 0.595]** | 0.629 [0.580, 0.677] / 0.487 [0.401, 0.570] |
| LLM C (instructions + sensor map + events) | 0.540 [0.459, 0.628] / 0.353 [0.261, 0.466] | **0.592 [0.526, 0.652] / 0.400 [0.300, 0.508]** | 0.576 [0.532, 0.617] / 0.371 [0.294, 0.453] |
| Task prior | 0.700 [0.623, 0.774] / 0.471 [0.365, 0.609] | **0.725 [0.673, 0.772] / 0.511 [0.411, 0.614]** | 0.733 [0.690, 0.772] / 0.520 [0.433, 0.602] |
| **Task + full duration** | 0.721 [0.641, 0.801] / 0.563 [0.441, 0.705] | **0.775 [0.720, 0.825] / 0.583 [0.459, 0.701]** | 0.760 [0.723, 0.794] / 0.564 [0.467, 0.655] |
| M2 final | 0.785 [0.723, 0.843] / 0.581 [0.458, 0.707] | **0.737 [0.671, 0.797] / 0.570 [0.438, 0.686]** | 0.742 [0.692, 0.793] / 0.573 [0.473, 0.670] |
| M5 final | 0.731 [0.663, 0.805] / 0.578 [0.453, 0.701] | **0.683 [0.610, 0.753] / 0.508 [0.383, 0.624]** | 0.675 [0.614, 0.739] / 0.493 [0.395, 0.597] |
| Duration alone (AUROC) | 0.635 | 0.647 | 0.661 |
| Random (AUROC) | 0.471 | 0.510 | 0.469 |

**Table 2. Top-k recall / precision**

| Score | Dev top 10% | Dev top 20% | **302 top 10%** | **302 top 20%** | 460 top 10% | 460 top 20% |
|---|---|---|---|---|---|---|
| LLM A | 0.186 / 0.550 | 0.305 / 0.450 | **0.216 / 0.613** | **0.341 / 0.492** | 0.226 / 0.652 | 0.346 / 0.500 |
| LLM B | 0.169 / 0.500 | 0.271 / 0.400 | **0.273 / 0.774** | **0.341 / 0.492** | 0.263 / 0.761 | 0.323 / 0.467 |
| LLM C | 0.119 / 0.350 | 0.203 / 0.300 | **0.216 / 0.613** | **0.284 / 0.410** | 0.180 / 0.522 | 0.263 / 0.380 |
| Task prior | 0.220 / 0.650 | 0.356 / 0.525 | **0.261 / 0.742** | **0.386 / 0.557** | 0.256 / 0.739 | 0.391 / 0.565 |
| Task + full duration | 0.254 / 0.750 | 0.441 / 0.650 | **0.250 / 0.710** | **0.420 / 0.607** | 0.226 / 0.652 | 0.414 / 0.598 |
| M2 final | 0.237 / 0.700 | 0.373 / 0.550 | **0.239 / 0.677** | **0.398 / 0.574** | 0.256 / 0.739 | 0.406 / 0.587 |
| M5 final | 0.203 / 0.600 | 0.424 / 0.625 | **0.216 / 0.613** | **0.398 / 0.574** | 0.195 / 0.565 | 0.361 / 0.522 |

The CIs for the top-k metrics are in `llm_merge.json`, `llm_merge_full460.json` and `data/phase2c/llm_merge.json`.

**Table 3. Paired differences, AUROC** (same activities within each column; 95% CI)

| Difference | Development (199) | **Holdout primary (302)** | Holdout extension (460) |
|---|---|---|---|
| **C − B** (knowledge grounding) | −0.046 [−0.114, 0.031] | **−0.052 [−0.106, 0.001]** | −0.053 [−0.096, −0.014] |
| **B − A** (raw sensor record) | −0.059 [−0.168, 0.042] | **−0.000 [−0.080, 0.079]** | −0.015 [−0.077, 0.052] |
| **A − task + duration** | −0.075 [−0.180, 0.028] | **−0.131 [−0.195, −0.072]** | −0.115 [−0.167, −0.064] |
| **B − task + duration** | −0.135 [−0.226, −0.053] | **−0.131 [−0.209, −0.061]** | −0.130 [−0.187, −0.076] |
| **C − task + duration** | −0.181 [−0.281, −0.081] | **−0.183 [−0.265, −0.109]** | −0.184 [−0.241, −0.129] |
| A − task prior | −0.054 [−0.154, 0.042] | **−0.081 [−0.149, −0.021]** | −0.089 [−0.142, −0.042] |
| B − task prior | −0.113 [−0.207, −0.023] | **−0.081 [−0.143, −0.022]** | −0.104 [−0.153, −0.053] |
| C − task prior | −0.160 [−0.257, −0.060] | **−0.133 [−0.199, −0.068]** | −0.157 [−0.210, −0.108] |

**Table 4. Paired differences, AUPRC** (95% CI)

| Difference | Development (199) | **Holdout primary (302)** | Holdout extension (460) |
|---|---|---|---|
| C − B | −0.038 [−0.127, 0.047] | **−0.095 [−0.170, −0.014]** | −0.116 [−0.172, −0.054] |
| B − A | −0.067 [−0.174, 0.039] | **+0.082 [−0.005, 0.169]** | +0.054 [−0.024, 0.135] |
| A − task + duration | −0.105 [−0.247, 0.008] | **−0.170 [−0.260, −0.080]** | −0.132 [−0.203, −0.053] |
| B − task + duration | −0.173 [−0.298, −0.069] | **−0.088 [−0.188, 0.006]** | −0.078 [−0.157, −0.003] |
| C − task + duration | −0.210 [−0.337, −0.108] | **−0.183 [−0.287, −0.070]** | −0.193 [−0.269, −0.110] |

**Pairs not computed on the holdout.** C − A, M2 − task + duration and M5 − task + duration were in the development merge. They are not in the frozen holdout merge (nor in the extension merge, which uses the same pairs), and they are not added afterwards. On the full holdout S2 set (§1.6, the same 460 activities), M2 − task + duration is −0.018 [−0.068, 0.034].

**Table 5. Within person** (persons with both classes; share of persons whose top-ranked activity is an error / mean within-person AUROC)

| Score | Development (18 persons; chance 0.50) | **302 (40 persons; chance 0.44)** | 460 (46 persons; chance 0.40) |
|---|---|---|---|
| LLM A | 0.61 / 0.65 | **0.58 / 0.63** | 0.63 / 0.66 |
| LLM B | 0.59 / 0.58 | **0.62 / 0.63** | 0.69 / 0.63 |
| LLM C | 0.53 / 0.57 | **0.61 / 0.63** | 0.59 / 0.58 |
| Task prior | 0.67 / 0.72 | **0.73 / 0.74** | 0.76 / 0.76 |
| Task + full duration | 0.61 / 0.64 | **0.78 / 0.78** | 0.74 / 0.77 |

**Table 6. Cost and latency** (actual usage at USD 2 in / USD 10 out per million tokens; latency is recorded per batch only)

| Condition | Development | Holdout 302 | Extension (158) |
|---|---|---|---|
| A | USD 0.37 | USD 0.56 | USD 0.29 |
| B | USD 0.79 | USD 1.17 | USD 0.62 |
| C | USD 1.15 | USD 1.70 | USD 0.89 |
| **Batch total** | USD 2.31 | USD 3.44 | USD 1.80 |
| **Batch processing time** | 153.7 s | 177.8 s | 176.6 s |

Mean tokens per call, input / output: A about 450 / 97; B about 1,300 / 125; C about 1,800 / 204, in every run. The LLM scores span 25–85, with medians 45–50 in every run and condition.

**In plain words** (interpretation; no cause is claimed)
- **Primary result (302 held-out activities).** A general-purpose LLM ranked erroneous activities worse than the simple task-and-duration baseline in every condition, by 0.13–0.18 AUROC. All three intervals exclude 0. Adding task instructions and a sensor map did not help: C was below B, AUROC −0.05 [−0.11, 0.00]. Adding the raw sensor record to task and duration made no AUROC difference (B − A 0.00 [−0.08, 0.08]).
- **Development (199) agrees in direction.** It is less precise: A − task + duration had an interval including 0 there.
- **The extension (460) agrees with the primary result on every comparison.**
  - Its intervals are narrower. C − B now excludes 0 (−0.05 [−0.10, −0.01]), and B − A stays near 0.
  - It is reported as a logged extension, not as the primary result.
- **No LLM condition beat the task prior either,** in either holdout table.

## 6. Plain-language summary (interpretation)

**Study A — can the sensors detect cognitive errors while a task is still under way?**
- At about 8 false alerts per 100 error-free activities, the frozen method, **a timer per task (M0), catches about one error in four** while the task is in progress: 0.25 [0.18, 0.32].
- None of the sensor-based methods did measurably better on the holdout:
  - the time-only GBT (M1) was nominally highest at 0.29;
  - the sensor-rich models were at 0.17–0.26;
  - their CIs overlap M0's.
- **Most errors are still missed.** About 72% are missed by M0. Detection is slow: median about 6½ minutes after onset. Only 3% of errors are caught within a minute.
- **S1 (sensor sequences catch errors sooner) is not supported:** +0.02 [−0.02, +0.07].
- **S2 is not supported** against the task prior (+0.01 [−0.04, +0.06]) or against task + full duration (−0.02 [−0.07, +0.03]). S2 asked whether, after a task ends, sensor patterns rank erroneous activities better than "which task is it and how long did it take".
- **A simple review list works.** Ranking finished activities by task and duration puts error rates at 65% in the top tenth, against 20% in the rest. That is useful as a review order, but it needs no sensor beyond task boundaries.

**Study B — can the sensors anticipate when the experimenter will step in?**
- **About one first prompt in six is anticipated within 30 s**, at about 9 false alerts per 100 unprompted activities: 0.17 [0.08, 0.27]. Almost entirely, this is because task 9's prompts come early and predictably.
- Adding ambient-sensor statistics (P2) or expected-event features (P3) did not give a demonstrated improvement:
  - the prespecified rule needed the CI to exclude 0 in both the full and restricted analyses, and it did not in either;
  - P2's higher point estimate came with more alerts.
- **There is a weak, uncertain ranking signal from sensors.** At the same task and elapsed time, P3 ranks pre-prompt moments above comparable unprompted ones in 62% of pairs [53%, 72%]. That is not enough to anticipate prompts usefully.
- **Scores do not rise before the prompt.**

**What is supported.**
- Elapsed time per task carries most of the detectable signal for errors and for prompts, on data the models never saw.
- Task + duration is a reasonable retrospective review order.

**What is not supported.**
- Any incremental benefit of ambient sensors over time and task in these two studies, for online detection, retrospective review or prompt anticipation.
- These results are **inconclusive about incremental benefit, not evidence of equivalence.** The CIs allow small gains or losses of a few points.
- They are **not a fundamental limit of sensing either.** Only 7 of 53 documented task steps have a documented sensor, and these sensors cannot see what a video-watching experimenter sees.

**Never claimed:** clinical need, diagnosis, replacement of a human observer, or any causal effect of prompting.
