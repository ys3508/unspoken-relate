# Unspoken — Phase 2 report (development data only)

**Scope.**
- Analyses follow `protocol-v1` (tag on commit `a331a43`) and use dev participants only.
- **No holdout record was read, scored or evaluated.**
- No API calls, no deep learning, no frontend.

**Code and outputs.**
- `scripts/phase2_cv.py` (build → cv → analyse).
- Outputs in `data/phase2/`:
  - `results.json`, all numbers below;
  - `oof_ticks.csv.gz`, out-of-fold tick scores for every method and configuration;
  - `cv_thresholds.json`, per-fold thresholds, fold assignment and versions.

**Reproduce:**
```bash
.venv/bin/python -I scripts/phase2_cv.py all
```
This takes about 5 minutes. Seed 20261202; Python 3.14.0, scikit-learn 1.9.1, numpy 2.5.5.

**Caveat on reading these numbers.** Every number below is a dev cross-validation estimate. Selecting one configuration out of three per method makes the selected numbers slightly optimistic. None of them is a holdout result.

## 1. Eligible counts

### 1.1 Dev, as used here

| Analysis | Positives | Error-free | Persons |
|---|---:|---:|---:|
| Primary (codes 8–9 excluded) | 323 | 770 | 183 |
| (a) no experimenter-event onsets | 311 | 770 | 183 |
| (b) no onsets < 10 s | 308 | 770 | 183 |
| All participants | 361 | 770 | 204 |

### 1.2 Holdout, counts only (`protocol.md` §3)

| Option | Positives | Error-free | Persons |
|---|---:|---:|---:|
| A, primary | 133 | 327 | 74 |
| B, also excluding listing-exposed instances | 43 | 327 | 74 |

- **Stop rule:** at least 40 positives in A are required. With 133, the rule is passed.
- **B is not a random subset.** It has 0 positives in tasks 3, 5 and 8.

**Dataset size:** 1,131 dev instances, 26,906 ticks of 10 s, 164 ambient sensors.

## 2. Methods as run

| ID | Configuration selected (best dev OOF sensitivity at 10/100) |
|---|---|
| M0 | — (no hyperparameters) |
| M1 | C3 (lr 0.05, 300 iterations, 7 leaves, L2 1.0) |
| M2 | C3 |
| M3 | C3 |
| M4 | C3 |
| OC | nu = 0.20 |

**Threshold calibration.** Inside each outer fold:
1. A 4-fold participant-grouped inner CV on the training part gives out-of-fold maximum scores for 605–634 training error-free instances.
2. The threshold is the lowest whose unmatched-alert rate on those instances is ≤ the budget.
3. It is applied unchanged to the outer validation participants.

No validation participant contributes to any reference: vocabulary, novelty sets, duration ECDFs, scalers, models or thresholds. Per-fold thresholds are in `results.json → thresholds_selected`.

## 3. Results, primary analysis

Participant-clustered 95% CIs come from 2,000 bootstrap resamples. "Unm./100" is unmatched alerts per 100 eligible error-free instances.

| Method | Budget | Sensitivity [95% CI] | Early | Missed | Unm./100 achieved [CI] | Unm./hour | Delay median (IQR), s |
|---|---:|---|---:|---:|---|---:|---|
| M0 time threshold | 5 | 0.102 [0.062, 0.143] | 0.019 | 0.879 | 4.8 [3.1, 6.5] | 0.79 | 318 (152–488) |
| | 10 | **0.180** [0.130, 0.227] | 0.037 | 0.783 | 9.7 [7.3, 12.5] | 1.59 | 315 (151–484) |
| | 20 | 0.235 [0.187, 0.287] | 0.068 | 0.697 | 20.3 [16.8, 23.9] | 3.31 | 243 (109–399) |
| M1 GBT time only | 5 | 0.136 [0.100, 0.172] | 0.028 | 0.836 | 4.2 [2.8, 5.7] | 0.68 | 340 (269–479) |
| | 10 | **0.204** [0.163, 0.246] | 0.074 | 0.721 | 10.4 [8.5, 12.3] | 1.70 | 257 (104–413) |
| | 20 | 0.217 [0.173, 0.262] | 0.152 | 0.632 | 18.2 [15.5, 20.8] | 2.97 | 209 (101–350) |
| M2 + event statistics | 5 | 0.118 [0.085, 0.153] | 0.065 | 0.817 | 4.0 [2.5, 5.7] | 0.66 | 213 (71–402) |
| | 10 | **0.189** [0.150, 0.230] | 0.108 | 0.703 | 8.8 [6.8, 11.2] | 1.44 | 152 (97–283) |
| | 20 | 0.276 [0.225, 0.324] | 0.201 | 0.523 | 19.4 [16.2, 22.4] | 3.16 | 83 (31–158) |
| M3 + sensor sequence | 5 | 0.080 [0.051, 0.111] | 0.050 | 0.870 | 3.6 [1.9, 6.0] | 0.59 | 84 (19–182) |
| | 10 | **0.146** [0.105, 0.185] | 0.099 | 0.755 | 7.3 [4.9, 10.3] | 1.19 | 54 (16–193) |
| | 20 | 0.232 [0.186, 0.283] | 0.167 | 0.601 | 14.4 [11.3, 17.8] | 2.36 | 60 (18–150) |
| M4 = M3 − t | 5 | 0.084 [0.053, 0.117] | 0.046 | 0.870 | 3.2 [1.5, 5.6] | 0.53 | 58 (13–189) |
| | 10 | **0.155** [0.116, 0.196] | 0.084 | 0.762 | 6.6 [4.3, 9.5] | 1.08 | 56 (12–205) |
| | 20 | 0.214 [0.169, 0.263] | 0.180 | 0.607 | 13.9 [10.8, 17.3] | 2.27 | 72 (18–165) |
| OC one-class SVM | 5 | 0.009 [0.000, 0.020] | 0.006 | 0.985 | 1.9 [1.1, 2.9] | 0.32 | 24 |
| | 10 | **0.028** [0.009, 0.049] | 0.022 | 0.950 | 5.3 [3.5, 7.3] | 0.87 | 99 |
| | 20 | 0.142 [0.102, 0.184] | 0.084 | 0.774 | 16.9 [13.1, 20.9] | 2.76 | 112 (37–294) |

**Alert burden.** M0–M2 reach close to the target rate. M3, M4 and OC fall short at every budget: M3 reaches 7.3 per 100 at 10 and 14.4 at 20. Their inner-CV thresholds are conservative, because models fitted on 3/4 of the training data give more extreme scores on unseen error-free instances. Part of M3's lower sensitivity is therefore unspent alert budget.

**All configurations, sensitivity at 10/100** (`results.json → all_configs_primary`):

| Method | Configurations (sensitivity at 10/100) | Selected |
|---|---|---|
| M1 | C1 0.198, C2 0.198, C3 0.204 | C3 |
| M2 | C1 0.186, C2 0.183, C3 0.189 | C3 |
| M3 | C1 0.142, C2 0.102, C3 0.146 | C3 |
| M4 | C1 0.142, C2 0.108, C3 0.155 | C3 |
| OC | nu 0.05: 0.025, 0.10: 0.025, 0.20: 0.028 | nu 0.20 |

### 3.1 Cumulative detection curve (budget 10/100)
F(s) is the share of **all** 323 eligible positives detected post-onset within s seconds of the first onset.

| s (seconds) | 30 | 60 | 120 | 300 | 558 (s_max) |
|---|---:|---:|---:|---:|---:|
| M0 | 0.003 | 0.009 | 0.034 | 0.090 | 0.161 |
| M1 | 0.022 | 0.040 | 0.053 | 0.127 | 0.204 |
| M2 | 0.022 | 0.034 | 0.071 | 0.146 | 0.186 |
| M3 | **0.056** | **0.080** | **0.093** | 0.124 | 0.146 |
| M4 | 0.062 | 0.084 | 0.099 | 0.130 | 0.155 |
| OC | 0.006 | 0.012 | 0.019 | 0.028 | 0.028 |
| Share of positives with remaining observation < s | 0.341 | 0.452 | 0.601 | 0.799 | 0.947 |

The bottom row is the denominator problem. The median positive has only 79 s of observation left after its first onset, so a delay of several minutes is impossible for most errors.

### 3.2 Results by task (primary analysis, budget 10/100, sensitivity with early-alert share in brackets)

| Task | Positives / error-free / persons | M0 | M1 | M2 | M3 | M4 | OC |
|---|---|---|---|---|---|---|---|
| 1 sweep | 49 / 99 / 148 | 0.16 (0.00) | 0.02 (0.00) | 0.18 (0.04) | **0.24** (0.06) | 0.24 (0.06) | 0.02 |
| 2 meds | 35 / 100 / 135 | 0.14 (0.06) | 0.14 (0.03) | 0.09 (0.03) | 0.00 (0.06) | 0.00 | 0.09 |
| 3 card | 33 / 105 / 138 | 0.09 (0.03) | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 |
| 4 dvd | 50 / 90 / 140 | 0.46 (0.02) | **0.70** (0.02) | 0.48 (0.10) | 0.18 (0.10) | 0.20 | 0.00 |
| 5 plants | 8 / 164 / 172 | below the subgroup minimum (fewer than 20 positives) | — | — | — | — | — |
| 6 phone | 26 / 99 / 125 | 0.15 (0.12) | 0.00 (0.04) | 0.04 (0.04) | 0.00 | 0.00 | 0.00 |
| 7 cook | 64 / 36 / 100 | 0.13 (0.03) | 0.39 (0.33) | 0.36 (0.41) | 0.36 (0.30) | 0.39 (0.22) | 0.03 |
| 8 outfit | 58 / 77 / 135 | 0.05 (0.05) | 0.00 | 0.02 | 0.03 (0.05) | 0.03 | 0.03 |

**The global budget concentrates alerts in a few tasks.**
- Time-only models spend almost all of it on tasks 4 and 7.
- Task 7 (cook) has 64 positives but only 36 error-free instances. A third of its positives get early alerts, so a long cooking duration predicts an error only loosely in time.
- Tasks 3, 6 and 8 are essentially undetected by every method.

## 4. Paired comparisons (difference A − B, participant-clustered 95% CI)

| Comparison | Budget | Δ sensitivity | Δ unm./100 | Δ early share |
|---|---:|---|---|---|
| **M2 − M1** | 5 | −0.019 [−0.054, 0.016] | −0.1 [−2.0, 1.8] | +0.037 [0.015, 0.061] |
| | **10** | **−0.015 [−0.055, 0.024]** | −1.6 [−3.8, 0.9] | +0.034 [0.003, 0.066] |
| | 20 | +0.059 [0.000, 0.115] | +1.2 [−2.0, 4.5] | +0.050 [0.010, 0.093] |
| **M3 − M1** | 5 | −0.056 [−0.106, −0.006] | −0.5 [−2.8, 2.4] | +0.022 [−0.006, 0.051] |
| | **10** | **−0.059 [−0.111, −0.003]** | −3.1 [−5.8, 0.1] | +0.025 [−0.020, 0.068] |
| | 20 | +0.015 [−0.042, 0.076] | −3.8 [−7.2, 0.0] | +0.015 [−0.031, 0.068] |
| M3 − M2 | 10 | −0.043 [−0.092, 0.003] | −1.6 [−3.7, 0.7] | −0.009 [−0.051, 0.031] |
| M4 − M3 | 10 | +0.009 [−0.007, 0.025] | −0.6 [−1.3, 0.0] | −0.015 [−0.030, −0.003] |
| M1 − M0 | 10 | +0.025 [−0.016, 0.071] | +0.6 [−2.1, 3.1] | +0.037 [0.008, 0.070] |
| OC − M1 | 10 | −0.176 [−0.219, −0.131] | −5.1 [−7.7, −2.3] | −0.053 [−0.087, −0.021] |

**Robustness of M2 − M1 and M3 − M1 at 10/100:**

| Analysis | M2 − M1 | M3 − M1 |
|---|---|---|
| (a) no experimenter onsets | −0.010 [−0.048, 0.031] | −0.032 [−0.085, 0.021] |
| (b) no onsets < 10 s | −0.010 [−0.050, 0.031] | −0.065 [−0.116, −0.012] |
| All participants | −0.014 [−0.053, 0.023] | −0.053 [−0.101, −0.003] |

## 5. What sensor information adds beyond time-only modelling

1. **No gain in sensitivity at the primary budget.**
   - M2 is statistically indistinguishable from M1 at 10/100.
   - M3 is *lower*, by 0.059 [0.003, 0.111]. Part of that gap is the under-spent alert budget (7.3 vs 10.4 per 100).
   - At 20/100, M2 gains +0.059, but the CI lower bound is 0.000.
2. **Sensors buy timeliness, not coverage.**
   - With sensor features, the detections that do happen come much sooner after the onset: median delay 54 s for M3 vs 257 s for M1 at 10/100.
   - The share of all positives detected within 60 s doubles: 0.080 vs 0.040.
   - Time-only models mostly fire when an activity has simply run long, often minutes after the marked error.
   - So sensors change *which* errors are found and *when*. They do not change *how many* are found.
3. **Explicit elapsed time adds nothing once sensor counts are present.** M4 ≈ M3, as expected: cumulative counts encode duration.
4. **The Das-style one-class detector fails under a budget** (0.028 at 10/100). In this setting, "unusual relative to error-free sensor patterns" does not track annotated errors.
5. **Overall level.** At 10 unmatched alerts per 100 error-free activities, every method detects about 15–20% of annotated errors after onset. About 70–80% are missed.
   - A large share of errors leave little remaining observation time (§3.1).
   - Several tasks are essentially undetected.

   This is a weak signal. Nothing here supports clinical claims.

**Provisional selection under §5.4.** M1 has the best dev sensitivity among {M0–M3}, but M1 − M0 = +0.025 [−0.016, 0.071] includes 0. **The prespecified rule therefore picks M0**, the per-task elapsed-time threshold. M2 and M3 do not beat M1. This selection is fixed only at `evaluation-v1`.

## 6. LLM baseline: cost table (design only; status incomplete)

No budget is authorised and no call has been made. Prices come from the public documentation and were not verified live (no key). The assumptions are in `protocol.md` §6.3: 23.8 calls per instance, about 612 input tokens per call, output about 10 (Haiku) or 200 (Opus).

| Total budget | Haiku 5.5, standard | Opus 5.5, standard | Opus 5.5, batch |
|---|---|---|---|
| USD 10 | full holdout A (460 instances, ≈ 11k calls, ≈ $0.73) plus dev development | 65 instances, ≈ 1.6k calls, 0.95 M input / 0.31 M output tokens | 130 instances |
| USD 25 | as above | 162 instances, ≈ 3.9k calls | 325 instances |
| USD 50 | as above | 325 instances, ≈ 7.7k calls | full holdout A |
| USD 150 | as above | full holdout A (≈ $71) plus dev pilot | full A, offline experiment and dev |

The offline full-sequence experiment costs about $0.0001 per instance on Haiku and $0.009 per instance on Opus.

## 7. Protocol changes logged
`docs/protocol-changes.md` has four clarifications dated 2026-12-02. All are implementation details that protocol-v1 did not specify, and none changes a rule or the endpoint:
- prefix grouping, and the no-event sentinel for time since last event;
- vocabulary rule and last-sensor coding;
- monotone score extension for M0 and OC;
- inner-fold seeds.

## 8. Remaining blockers and open items
1. **LLM baseline incomplete.** It needs an authorised budget and a key in `.env`. Pricing and model availability need a live check.
2. **`evaluation-v1` is not built.** It needs:
   - `scripts/evaluate_final.py`, the only script the holdout lock admits;
   - the final model refit on all dev data, with thresholds from dev OOF scores;
   - data hashes and the pinned `requirements.txt`.
3. **Threshold conservativeness for flexible models.** M3, M4 and OC under-spend their budget. A change to the calibration, such as more inner folds, would be a protocol change and must be logged before `evaluation-v1`.
4. **Option B is small** (43 positives) and task-skewed. It is a sensitivity check only.
5. **Error codebook not obtained.** We cannot tell which error types are detectable. The default is to request it from the authors.
6. **Pushing.** Commits are local; nothing has been pushed, per instructions.
