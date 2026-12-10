# Redistribution review of the interface data (before public deployment)

Written 2026-12-03. This review covers `data/interface/` (`studyA_activities.json`, `studyB_activities.json`, `results.json`). It is not legal advice. The decision to publish is the owner's, and may need the data owner's or an ethics board's view.

## 1. Licence: redistribution is permitted, with conditions

| Item | Finding |
|---|---|
| Licence | All CASAS records used (Zenodo 15716889 and 15717153; Diane Cook, CASAS, Washington State University) are **CC-BY-4.0**, open access (`docs/data-manifest.md`, `data/raw/zenodo_meta/`) |
| What CC-BY-4.0 allows | Sharing and adapting, including derived event timelines |
| Attribution required | Credit the creator and the Zenodo DOIs, link the licence, and **state that the data were changed** (trimmed to task windows, relative times, derived scores added) |
| Citation request | The dataset README asks users to cite the Das et al. paper |

**What the site needs:** a visible attribution and licence notice, with the DOIs and the paper citation.

## 2. Anonymity: the hashed IDs do not prevent linkage

- **Every exported activity is unique.** That holds for 1,093 of 1,093 Study A activities and 666 of 666 Study B activities, on their first 10 events alone (time to 0.1 s, sensor, message).
- **The source data is public.** That includes the per-participant `diagnosis.txt`.
- **So anyone can link an exported timeline back to its CASAS participant number** by matching it against the Zenodo files. From there they can reach that participant's diagnosis code and all their other recorded tasks.
- **The salted hash only hides our internal ID, not the person's record.**

**Mitigating factors:**
- The CASAS participant numbers are pseudonyms. No name, date of birth, address or date appears in the source or the export.
- The source is already public under CC-BY.
- So the export reveals no new identity information.

**What the export adds.** It attaches **new, model-generated judgements** to records that can be linked to a participant with a diagnosis:
- Study A: `review_score`, `priority_band`;
- Study B: `alert_s_at_10_per_100`.

Shown on a public page beside a replay, these could read as a statement about that person. That is the main risk to address, not the licence.

## 3. Options (owner's decision)

| Option | What it does | Cost to the experience |
|---|---|---|
| A. Publish as is, with attribution and a notice | Legal under CC-BY; relies on the source being public | Leaves linkable, model-generated judgements about diagnosed participants online |
| **B. Curate a small set of replays (recommended for the public site)** | A handful of activities chosen for the story, each shown with its score. The full export stays in the repository, not on the site | Small. Home Replay needs only a few good examples |
| C. Coarsen the published timelines | Round times to whole seconds and add a small time jitter | Weakens linkage only slightly: sensor order alone is distinctive. Changes what the replay shows, so it must be labelled |
| D. Ask CASAS / the data owner | Confirms their consent and terms cover a public, interactive redisplay of individual sessions alongside new model judgements | Time |

**Whichever option is chosen:**
- Keep the existing limitation statements on every view.
- Never show a diagnosis code.
- Publish no holdout per-person record. That is already the rule: the export holds development data only.

## 4. Other points for the website

- **The Study A export contains no observer error annotation.** It has the review score and band, but not the annotated error, its onset, or the online alert outcome. A "what the observer annotated" reveal in Home Replay for Study A, or any per-activity statement that an error was caught or missed, needs those fields added to the export.
  - `scripts/make_interface_data.py` is a frozen-hashed artefact. Changing it is a logged, post-evaluation change to the interface code only, not to any result.
- **The Study B export supports a sensor-vs-observer contrast directly.** It has `observer_first_prompt_s`, the model's `alert_s_at_10_per_100` and the tick scores.
  - Statements like "the model alerted N s before the prompt" or "no alert before the prompt" follow from the exported model output.
- **Care Review budgets.** Validated statistics exist only at these budgets:
  - **review bands:** top 10%, next 20%, rest;
  - **retrospective ranking:** top 10% and top 20% recall and precision, development and holdout.

  The online alert budgets 5/10/20 per 100 belong to live detection, not to the review list.
