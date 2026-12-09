# Data Inventory & Research Gap Analysis

Date: 2026-12-09. Investigation only. No model was trained, no earlier result was changed, the earlier holdout was not touched, and no records from different participants or datasets were combined.

| File | What it is |
|---|---|
| `data-inventory.md` | **Research Data Inventory.** Real datasets: open files inspected (A), application-gated programmes (B), radar (C), other candidates (D) |
| `data-inventory.csv` | The same inventory, one row per dataset |
| `data-source-manifest.json` | Records, versions, file names, sizes, checksums, what was downloaded |
| `label-provenance-audit.md` | How each dataset's labels were produced, and whether they are independent of the sensors |
| `research-gap-analysis.md` | What the available data can and cannot support |
| `sensor-hardware-inventory.md` | **Sensor & Hardware Inventory.** What sensor classes can measure. Not evidence of validity |
| `prospective-data-inventory.md` | **Prospective Data Inventory.** Data that does not exist yet and would need consent and collection |
| `proposed-evaluation-protocol.md` | Draft protocol for a new, separate study. Not frozen |
| `references.md` | Every source, with how it was checked |
| `biomni/` | A separate investigation's report and tables, kept as received |
| `biomni-reconciliation.md` | That report checked against files and records: what agrees, what the files contradict, what to adopt |
| `tools/` | Scripts that produced the file-level numbers |
| `audit-output/` | The scripts' aggregate outputs |

The three inventories are kept apart on purpose: what exists, what could be installed, and what would have to be collected are different kinds of statement.

Downloaded data lives in `data/raw/external/`, which is git-ignored. It is not part of this repository.
