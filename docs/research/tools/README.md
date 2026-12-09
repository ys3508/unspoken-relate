# Audit scripts

These scripts produced every number marked **F** in `docs/research/`. They read local copies of openly published files and print aggregate statistics. They fit no model, write no file, and use only the Python standard library.

## Get the data

The data is not in this repository. Download it from the records listed in `../data-source-manifest.json` into `data/raw/external/`, which is git-ignored. Compare each file's MD5 with the manifest before use.

| Dataset | Record | Local directory |
|---|---|---|
| TIHM | https://zenodo.org/records/7622128 | `data/raw/external/tihm_zenodo-7622128/` (unzip into `extracted/`) |
| MAISON-LLF v4 | https://zenodo.org/records/17943110 | `data/raw/external/maison-llf-v4_zenodo-17943110/` |
| RESILIENT v3 | https://zenodo.org/records/16755408 | `data/raw/external/resilient-v3_zenodo-16755408/` (leave the zips packed) |
| Smart Home, four countries | https://zenodo.org/records/14243471 | `data/raw/external/smarthome-4eu_zenodo-14243471/` (`event_data.zip` only, left packed) |

## Run

Run from the repository root. `-I` keeps Python from importing anything out of the data directory.

```bash
python3 -I docs/research/tools/tihm_profile.py data/raw/external/tihm_zenodo-7622128/extracted/Dataset
python3 -I docs/research/tools/tihm_label_thresholds.py data/raw/external/tihm_zenodo-7622128/extracted/Dataset
python3 -I docs/research/tools/tihm_label_days.py data/raw/external/tihm_zenodo-7622128/extracted/Dataset
python3 -I docs/research/tools/maison_llf_profile.py data/raw/external/maison-llf-v4_zenodo-17943110
python3 -I docs/research/tools/resilient_profile.py data/raw/external/resilient-v3_zenodo-16755408
python3 -I docs/research/tools/smarthome4eu_profile.py data/raw/external/smarthome-4eu_zenodo-14243471
python3 -I docs/research/tools/biomni_checks.py data/raw/external/tihm_zenodo-7622128/extracted/Dataset data/raw/external/maison-llf-v4_zenodo-17943110 docs/research/biomni
```

## What each script reports

| Script | Output file in `../audit-output/` | Reports |
|---|---|---|
| `tihm_profile.py` | `tihm_profile.txt` | Table sizes, participants per table, coverage in patient-days, modality overlap, label counts and timing |
| `tihm_label_thresholds.py` | `tihm_label_thresholds.txt` | How often a reading beyond the published thresholds precedes each physiology label, and the reverse |
| `tihm_label_days.py` | `tihm_label_days.txt` | Same-day comparison of label days against other days, per vital sign |
| `maison_llf_profile.py` | `maison_llf_v4_profile.txt` | Rows per participant, date ranges, clinical assessment timing, coverage indicators, data dictionary |
| `resilient_profile.py` | `resilient_v3_profile.txt` | Demographics, assessment completeness, per-table coverage, table schemas, sampling intervals |
| `smarthome4eu_profile.py` | `smarthome4eu_events_profile.txt` | Homes, countries, rooms, sensor types, date range and per-home coverage in the event file |
| `biomni_checks.py` | `biomni_checks.txt` | File-level figures used in `../biomni-reconciliation.md` |

## Rules these scripts follow

- No participant-level row is printed. Outputs are counts, quantiles and schema.
- No dataset is joined to another. Each script reads one dataset.
- Nothing here touches the earlier CASAS holdout or any earlier result file.
- Python 3.10 or later.
