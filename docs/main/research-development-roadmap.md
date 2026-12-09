# Unspoken — Research and development roadmap
Date: 2026-12-09 | Proposed; dependencies, not deadlines

Goal: a local-first, camera-free evidence-grounded ambient care intelligence system. Keep engineering correctness, behavioral research and clinical utility distinct. Source: December 9 reconciliation, inventory and protocol drafts; companion intelligence spec v0.2 and ontology v0.1.

| Stage | Work | Exit gate |
|---|---|---|
| 0 Research governance | Preserve V1 and Biomni originals, disclose aggregate holdout exposure, explicit CASAS development allowlist, reconcile inventories, license checks, local-only real data | reviewed manifest, no old-holdout parsing, dataset-specific claim boundaries |
| 1 Executable foundation | Pin Relate release; persistence/transaction/Cypher spike; normalized schema and synthetic fixtures; as-of clock, namespaces, labels separate | durable restart, schema/identity/time checks, no real participant data in fixtures |
| 2 Intelligence core | coverage states, routines, competing hypotheses, evidence receipts, dependency watches, revision, isolated what-if, deterministic rendering | T01–T23 invariants and independent answer keys; failed cases reported |
| 3 Real-data feasibility | TIHM household activity, sleep/vitals alignment and shared gap; European/CASAS free-living baseline; MAISON daily descriptive view; RESILIENT optional sleep/watch view | per-source adapter tests, no identity overclaim, no false negatives from missing label, no future imputation used online |
| 4 Fair architecture benchmark | normalized SQL vs Relate, same evidence and rules; correctness, provenance, revision scope, latency, query/change effort | reproducible output and graph store; report parity or disadvantage honestly |
| 5 Product interaction | three research demos, resident/caregiver preferences, uncertainty, evidence drawer, open verification workflow, synthetic notifications | every demo marked real aggregate/local replay/synthetic; no live alerts or efficacy claims |
| 6 New scientific work | unify E1–E6 and protocol, review literature full texts, prespecify endpoints and grouped splits, evaluate matched data tiers and baselines | approved frozen protocol and feasible independent outcomes; no TIHM clinical sensitivity or false alarm claims |
| 7 Access and collaboration | TIHM rejected-alert/license request, MAISON embargo and imputation clarification, CART/Life Lab/Minder agreements, verify 23-home candidate and Glasgow | written access/processing permission, clinical endpoints and ethics review where required |
| 8 Hardware and prospective | bench testing nonvisual sensors, coverage and uptime telemetry, resident consent/feedback, prospective independent outcomes, reader study then field study | predefined safety plan and real outcome verification; deployment only after appropriate approvals and operational readiness |

## Parallel work packages
Claude Code: repository reconciliation and implement stages 0–2, then adapters and benchmark; avoid modifying canonical V1 files except owner-approved dated disclosure. Biomni: full-text applicability checks and new dataset discovery, not repeated unrestricted CASAS profiling. Owner: product workflows, acceptable monitoring/consent, claims review, decide endpoints and prospective partnerships. No work is represented here as already executed.

## Demo plan
1. Silent Home: local TIHM aggregate replay of June 15–16 activity gaps. Compare plain inactivity rule with coverage-aware graph; later source corroboration revealed separately. Do not invent device logs.
2. Same Signal, Different Context: fixed, outcome-blind selection of comparable windows, available sleep vs missing; show what changes and what remains unknown. If no eligible pair, report that and use explicitly synthetic fixture. No clinical outcome claim.
3. Alert That Changed Its Mind: isolated synthetic late record and caregiver verification scenario with version history, scoped watches, evidence receipt, and historical cutoff preserved. If based on a real aggregate, clearly distinguish synthetic branch. Real participant stores not public.

## Research decisions before modeling
Use one reconciled protocol, not two. TIHM label reproduction and selected-positive review are not clinical accuracy; no conventional false-alert rate, specificity, sensitivity, precision or event-onset lead time. Use descriptive positive coverage only with clear denominators and unknown negatives. MAISON outcomes are 72 repeated assessment periods in 18 people, not 1,008 independent samples; unflagged imputation limits forward inference. RESILIENT 48 paired cognitive assessments, version risk. No cross-cohort person fusion or cross-endpoint validation claims. Determine minimum effects and sample size with independent outcome data; use participant-level uncertainty and time-aware leakage guards. Clinical utility study requires verified negatives/missed events, actual event times, reviewer decisions and appropriate ethics approval.

## Immediate build gate
Approve proposed specs; ask Claude to inspect current repository and `docs/main/` without overwriting unknown work. Commit audit materials separately after checking raw-data exclusion. Run synthetic-only graph spike and acceptance fixtures before real-data ingestion. The research protocol, clinical rules and hardware choice remain unfrozen. Long-term work is not reduced to competition submission scope.
