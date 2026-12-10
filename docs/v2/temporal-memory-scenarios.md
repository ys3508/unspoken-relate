# Temporal memory: synthetic development scenarios and expected behaviour

Written before implementation (Phase 3, B6). These are public engineering scenarios on invented data, not hidden evaluation cases. Every number used here is a development parameter of rule set `mem/0.1-unvalidated`: it is versioned, carried on every memory object, and **not validated** on any population or for any care purpose.

## World

Synthetic release `synthetic:mem1` (UTC). Days D01–D16 in March 2026; a UTC day is the summary period (local-day periods need the time-basis design that is still open).

- **home-a** (`single_occupant`): kitchen and hall motion channels, and a front-door contact channel (`door_open`).
- **home-b** (`multi_occupant`): one lounge motion channel. It exists to show isolation and household-level attribution.
- Reference period: D01–D10. Monitoring period: D11–D16.
- Routine: kitchen detections every day at fixed times. D01–D10 counts vary within a narrow band; door openings are 2–3 a day.

Development parameters (`mem/0.1-unvalidated`):
- At least 10 eligible reference days.
- The interval method is the V1 order statistic `personal()` (spec V2-12).
- A change is sustained when at least 4 of the last 5 eligible monitoring days fall outside the reference interval in the same direction.
- At least 5 eligible monitoring days are needed for a monitoring assessment.

## Objects

| Object | Graph label | Holds |
|---|---|---|
| Period summary | `Feature` (derived, versioned) | Household, spaces, construct, day window, cut-off, `known_by`, completeness, valid values over verified time only, missing and unusable intervals, the per-space observation assessments it rests on, rule version |
| Reference baseline | `RoutineVersion` with `stage = reference` | Interval per value key from eligible reference days, support, parameters, cut-off, attribution |
| Candidate baseline | `RoutineVersion` with `stage = candidate` | The same, from the days of a sustained change. Never used as the reference |
| Approved baseline | `RoutineVersion` with `stage = approved` | Exists only after a journalled approval naming the exact candidate version |
| Change record | `ChangeRecord` | Per-day classification, sustained or not, direction, alternative explanations, and what could not be assessed. No cause and no risk |

## Scenarios and expected behaviour

| # | Scenario | Expected |
|---|---|---|
| M01 | Kitchen outage 10:00–14:00 on D12 | The D12 summary is `partial`: its counts cover verified time only, the outage is listed as an unusable interval, and the day is not eligible. It is never a zero-activity day |
| M02 | D13: heartbeat only, no verified coverage for the kitchen | Summary value is absent (`no_verified_coverage`), not 0 |
| M03 | Door verified all day on D14 with no openings | Value 0 with `complete` coverage: a verified zero, distinguishable from M02 |
| M04 | Resident-level memory requested for home-a or home-b | Abstains with `attribution_unavailable`. Household-level memory is produced and labelled `household` |
| M05 | D12–D16 kitchen counts fall clearly below the reference interval | A change record with `observed_pattern_change`, direction `lower`, listing the supporting day summaries and naming no cause. A candidate baseline is created from those days. The reference baseline keeps its version and values |
| M06 | Candidate without approval | Stays `candidate`. Nothing becomes `approved` until an approval record naming that candidate version is journalled. An approval naming a wrong version, or a non-candidate, is refused |
| M07 | One low day (D11) and otherwise normal days | D11 is a departure. No sustained change; the reference baseline is unchanged |
| M08 | Kitchen channel failure on D12–D16 (unavailable coverage) | Days are classified `device_failure`. The change record says `not_assessable` and lists the outage; it never reports a lower pattern or a decline |
| M09 | Hall channel relocated to the bedroom from D14 | Hall days after the move are `device_relocation`, not a change in hall activity |
| M10 | Household composition context fact (a visitor stays from D13) | The change record lists `household_composition_change` as an alternative explanation; it does not resolve the cause |
| M11 | Late kitchen detection for D05, known after the first baseline | The D05 summary gets v2 and the reference baseline gets v2 (D05 is a source). The change record is revised only if its comparison changes. home-b and unrelated constructs are untouched. Baseline v1 stays readable as known at its cut-off |
| M12 | Correction of the coverage record for D15 | Only the D15 summary and the objects that depend on it get new versions |
| M13 | Historical baseline | A baseline at the D10 cut-off uses no record known after it; recomputing it at that cut-off after later data equals the stored v1 (spec T04) |
| M14 | Rebuild | A store rebuilt from the journal and drained by the worker has the same memory objects, versions included |
| M15 | Relate and SQLite | Same memory objects and same content hash |

## Not in scope

Out of scope here:
- A cause or diagnosis, and any risk score.
- Sleep, nutrition, medication adherence, or who in the household was active.
- Thresholds for care action.
- Notifications.
