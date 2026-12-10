# Clean-clone verification run

A record of one timed run of the public Level 1 check, used for the sentence in the Evidence Lab's reproduce section
(`web/public/data/verification-run.json`). This verifies the published results; it does not re-run the experiments.

| Field | Value |
|---|---|
| Date and time (start, UTC) | 2026-12-06T05:44:25Z |
| Repository | https://github.com/ys3508/Unspoken.git, branch `main`, freshly cloned into a new temporary directory |
| Commit cloned | `9687971f29df8d094d762ad4bd117e3ee7550bee` |
| Commands | The two commands of the README section "Quick public check", exactly as written (below) |
| Timed span | From the start of the first command (creating the virtual environment) to the last line of output |
| Wall-clock time | **32.4 s** |
| Exit status | 0 |
| Last line | `RESULT: PUBLIC LEVEL-1 CHECKS PASSED; LEVEL 2/3 CHECKS LISTED ABOVE WERE NOT EXECUTED` |
| Operating system | macOS 15.7.7 (build 24G720), Apple silicon |
| Python | 3.14.0 (python.org framework build); pip 25.2 in the new virtual environment |
| Virtual environment | Created new by the first command; no existing environment reused |
| pip cache | Warm: every package was installed from the local pip cache (46 "Using cached" lines, no downloads). A cold cache would add download time |
| Clone time | Not included in the timed span |

Commands, as in the README:

```bash
python3.14 -m venv .venv && .venv/bin/python -m pip install -r requirements-lock.txt
.venv/bin/python public_verify/verify_public.py
```

Full output (the temporary directory path in pip's upgrade notice is replaced by `<clone>`):

```text
Collecting annotated-types==0.8.0 (from -r requirements-lock.txt (line 1))
  Using cached annotated_types-0.8.0-py3-none-any.whl.metadata (15 kB)
Collecting anthropic==2.16.0 (from -r requirements-lock.txt (line 2))
  Using cached anthropic-2.16.0-py3-none-any.whl.metadata (3.6 kB)
Collecting anyio==4.16.0 (from -r requirements-lock.txt (line 3))
  Using cached anyio-4.16.0-py3-none-any.whl.metadata (4.7 kB)
Collecting cloudpickle==3.1.3 (from -r requirements-lock.txt (line 4))
  Using cached cloudpickle-3.1.3-py3-none-any.whl.metadata (7.1 kB)
Collecting docstring_parser==0.18.0 (from -r requirements-lock.txt (line 5))
  Using cached docstring_parser-0.18.0-py3-none-any.whl.metadata (3.5 kB)
Collecting h11==0.16.0 (from -r requirements-lock.txt (line 6))
  Using cached h11-0.16.0-py3-none-any.whl.metadata (8.3 kB)
Collecting httpcore2==2.17.0 (from -r requirements-lock.txt (line 7))
  Using cached httpcore2-2.17.0-py3-none-any.whl.metadata (29 kB)
Collecting httpx2==2.17.0 (from -r requirements-lock.txt (line 8))
  Using cached httpx2-2.17.0-py3-none-any.whl.metadata (12 kB)
Collecting idna==3.20 (from -r requirements-lock.txt (line 9))
  Using cached idna-3.20-py3-none-any.whl.metadata (7.2 kB)
Collecting jiter==0.19.0 (from -r requirements-lock.txt (line 10))
  Using cached jiter-0.19.0-cp314-cp314-macosx_11_0_arm64.whl.metadata (5.2 kB)
Collecting joblib==1.6.0 (from -r requirements-lock.txt (line 11))
  Using cached joblib-1.6.0-py3-none-any.whl.metadata (6.5 kB)
Collecting narwhals==2.30.0 (from -r requirements-lock.txt (line 12))
  Using cached narwhals-2.30.0-py3-none-any.whl.metadata (15 kB)
Collecting numpy==2.5.5 (from -r requirements-lock.txt (line 13))
  Using cached numpy-2.5.5-cp314-cp314-macosx_14_0_arm64.whl.metadata (6.6 kB)
Collecting opentelemetry-api==1.45.3 (from -r requirements-lock.txt (line 14))
  Using cached opentelemetry_api-1.45.3-py3-none-any.whl.metadata (1.4 kB)
Collecting pydantic==2.14.4 (from -r requirements-lock.txt (line 15))
  Using cached pydantic-2.14.4-py3-none-any.whl.metadata (143 kB)
Collecting pydantic_core==2.50.5 (from -r requirements-lock.txt (line 16))
  Using cached pydantic_core-2.50.5-cp314-cp314-macosx_11_0_arm64.whl.metadata (6.6 kB)
Collecting scikit-learn==1.9.1 (from -r requirements-lock.txt (line 17))
  Using cached scikit_learn-1.9.1-cp314-cp314-macosx_12_0_arm64.whl.metadata (9.3 kB)
Collecting scipy==1.18.1 (from -r requirements-lock.txt (line 18))
  Using cached scipy-1.18.1-cp314-cp314-macosx_14_0_arm64.whl.metadata (62 kB)
Collecting sniffio==1.3.1 (from -r requirements-lock.txt (line 19))
  Using cached sniffio-1.3.1-py3-none-any.whl.metadata (3.9 kB)
Collecting threadpoolctl==3.8.0 (from -r requirements-lock.txt (line 20))
  Using cached threadpoolctl-3.8.0-py3-none-any.whl.metadata (29 kB)
Collecting truststore==0.10.5 (from -r requirements-lock.txt (line 21))
  Using cached truststore-0.10.5-py3-none-any.whl.metadata (4.5 kB)
Collecting typing-inspection==0.4.5 (from -r requirements-lock.txt (line 22))
  Using cached typing_inspection-0.4.5-py3-none-any.whl.metadata (2.6 kB)
Collecting typing_extensions==4.16.0 (from -r requirements-lock.txt (line 23))
  Using cached typing_extensions-4.16.0-py3-none-any.whl.metadata (3.3 kB)
Using cached annotated_types-0.8.0-py3-none-any.whl (13 kB)
Using cached anthropic-2.16.0-py3-none-any.whl (2.9 MB)
Using cached anyio-4.16.0-py3-none-any.whl (134 kB)
Using cached docstring_parser-0.18.0-py3-none-any.whl (22 kB)
Using cached httpx2-2.17.0-py3-none-any.whl (100 kB)
Using cached jiter-0.19.0-cp314-cp314-macosx_11_0_arm64.whl (316 kB)
Using cached opentelemetry_api-1.45.3-py3-none-any.whl (60 kB)
Using cached pydantic-2.14.4-py3-none-any.whl (494 kB)
Using cached sniffio-1.3.1-py3-none-any.whl (10 kB)
Using cached typing_extensions-4.16.0-py3-none-any.whl (45 kB)
Using cached cloudpickle-3.1.3-py3-none-any.whl (22 kB)
Using cached h11-0.16.0-py3-none-any.whl (37 kB)
Using cached httpcore2-2.17.0-py3-none-any.whl (86 kB)
Using cached idna-3.20-py3-none-any.whl (69 kB)
Using cached joblib-1.6.0-py3-none-any.whl (306 kB)
Using cached narwhals-2.30.0-py3-none-any.whl (510 kB)
Using cached numpy-2.5.5-cp314-cp314-macosx_14_0_arm64.whl (5.5 MB)
Using cached pydantic_core-2.50.5-cp314-cp314-macosx_11_0_arm64.whl (2.1 MB)
Using cached scikit_learn-1.9.1-cp314-cp314-macosx_12_0_arm64.whl (8.3 MB)
Using cached scipy-1.18.1-cp314-cp314-macosx_14_0_arm64.whl (20.5 MB)
Using cached threadpoolctl-3.8.0-py3-none-any.whl (32 kB)
Using cached truststore-0.10.5-py3-none-any.whl (19 kB)
Using cached typing_inspection-0.4.5-py3-none-any.whl (14 kB)
Installing collected packages: typing_extensions, truststore, threadpoolctl, sniffio, numpy, narwhals, jiter, idna, h11, docstring_parser, cloudpickle, annotated-types, typing-inspection, scipy, pydantic_core, opentelemetry-api, joblib, httpcore2, anyio, scikit-learn, pydantic, httpx2, anthropic

Successfully installed annotated-types-0.8.0 anthropic-2.16.0 anyio-4.16.0 cloudpickle-3.1.3 docstring_parser-0.18.0 h11-0.16.0 httpcore2-2.17.0 httpx2-2.17.0 idna-3.20 jiter-0.19.0 joblib-1.6.0 narwhals-2.30.0 numpy-2.5.5 opentelemetry-api-1.45.3 pydantic-2.14.4 pydantic_core-2.50.5 scikit-learn-1.9.1 scipy-1.18.1 sniffio-1.3.1 threadpoolctl-3.8.0 truststore-0.10.5 typing-inspection-0.4.5 typing_extensions-4.16.0

[notice] A new release of pip is available: 25.2 -> 26.3
[notice] To update, run: <clone>/.venv/bin/python -m pip install --upgrade pip
[L1] PASS                       release manifest: every file present with its recorded SHA-256  220 files
[L1] PASS                       public derivatives are labelled with their source and original SHA-256  24 derivatives
[L1] PASS                       canonical reporting table: every value re-read from its aggregate source  40 claims
[L1] PASS                       Study A M0: 33 detected + 4 early + 96 no alert = 133; not detected 100/133 = 75.2%  
[L1] PASS                       review bands: 46 + 92 + 322 = 460 activities, 30 + 40 + 63 = 133 errors, rates = counts  
[L1] PASS                       Prioritize six estimates: exact fractions, denominators (46), paired differences, CI ordering  bootstrap draws need the private score file (Level 3)
[L1] PASS                       TRACE S2: group denominators sum to 746; Wilson upper bounds recomputed from counts  
[L1] PASS                       synthetic pilot cost recomputed from returned usage (results)  $0.2915 (estimate, not billing)
[L1] PASS                       synthetic pilot cost recomputed from returned usage (corrective)  $0.4305 (estimate, not billing)
[L1] PASS                       corrective pilot E3: 80 proposed = 80 accepted + 0 rejected; 5 caveats  
[L1] PASS                       estimated total API spend 7.55 + pilots  $8.2720
[L1] PASS                       longitudinal: 28 homes, primary CI entirely negative (favours M1), 28/28 homes  
[L1] PASS                       TRACE verifier/renderer/schema tests (synthetic fixtures)  Ran 7 tests in 15.052s OK
[L1] PASS                       longitudinal analysis/inventory tests (synthetic)  Ran 9 tests in 0.014s OK
[L1] NOT_RUN_WITHHELD           TRACE-Synthetic suite tests/test_tsyn.py  imports tsyn/world.py and tsyn/oracle.py, which regenerate the locked 60-scenario evaluation answer keys and are withheld; private archive result: 30/30 OK with network denied (2026-12-04)
[L1] PASS                       research unit tests test_evaluate.py  Ran 14 tests in 0.096s OK
[L3] UNAVAILABLE_PRIVATE        research unit tests test_evaluate_final.py  Ran 16 tests in 0.161s FAILED (errors=2, skipped=1); errors only from withheld artefacts: data/final/holdout_fold_assignment.csv, frozen model/threshold/manifest artefacts
[L1] PASS                       research unit tests test_final_pipeline.py  Ran 3 tests in 0.000s OK (skipped=2) (includes skips: see -v)
[L1] PASS                       research unit tests test_holdout_lock.py  Ran 8 tests in 0.045s OK (skipped=1) (includes skips: see -v)
[L1] PASS                       research unit tests test_llm_extension.py  Ran 10 tests in 0.057s OK
[L3] UNAVAILABLE_PRIVATE        research unit tests test_m5_causal.py  Ran 0 tests in 0.001s FAILED (errors=1); errors only from withheld artefacts: data/phase2/ticks_dev.npz
[L1] PASS                       research unit tests test_phase2_causal.py  Ran 3 tests in 0.000s OK
[L1] PASS                       research unit tests test_studyb_eval.py  Ran 8 tests in 0.002s OK
[L2] NOT_RUN_NEEDS_PUBLIC_DATA  CASAS archives present and checksummed  run `python scripts/fetch_data.py --meta` (about 56 MB from Zenodo), then rerun this script
[L2] NOT_RUN_NEEDS_PUBLIC_DATA  development pipeline and final models (README Level 2 table)  documented commands; about 75 min; hashed IDs differ without the private salt
[L2] NOT_RUN_NEEDS_PUBLIC_DATA  longitudinal formal run (longitudinal/run.py --download)  also needs longitudinal/timezone_sources.csv (household-level source metadata, withheld pending owner decision)
[L3] PASS                       frozen artefacts present here match their frozen SHA-256  15 of 80
[L3] UNAVAILABLE_PRIVATE        frozen artefacts not in this tree  65 of 80 (models, thresholds, manifests, split/fold files) are kept in the private archive
[L3] UNAVAILABLE_PRIVATE        holdout per-activity outputs and scores (verify_results.py §4a–4b)  original participant-level artefact in the private archive
[L3] UNAVAILABLE_PRIVATE        LLM tables recomputed from cached responses (verify_results.py §4c)  original participant-level artefact in the private archive
[L3] UNAVAILABLE_PRIVATE        Prioritize bootstrap draws (posthoc/analysis.py on retro_scores.npz)  original participant-level artefact in the private archive
[L3] UNAVAILABLE_PRIVATE        TRACE S2 re-scoring on the participant-linked suite  original participant-level artefact in the private archive
[L3] UNAVAILABLE_PRIVATE        longitudinal per-home outputs (formal/SHA256SUMS)  original participant-level artefact in the private archive

SUMMARY {"NOT_RUN_NEEDS_PUBLIC_DATA": 3, "NOT_RUN_WITHHELD": 1, "PASS": 21, "UNAVAILABLE_PRIVATE": 8}
RESULT: PUBLIC LEVEL-1 CHECKS PASSED; LEVEL 2/3 CHECKS LISTED ABOVE WERE NOT EXECUTED
```
