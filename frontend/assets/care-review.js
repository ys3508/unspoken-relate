/* Prioritize (formerly Care Review): attention challenge, review journal with budget, evidence panels, frozen band figures.
   Reads data/research-status.json, data/evidence.json (frozen aggregates) and data/review-sample.json (curated
   development sample). Never changes a score, never invents an outcome. */
import { loadJSON, makeStatus, showState, pct, ci, duration, budgetCount, bandGlyph, compareToRange, BAND_LABEL } from "./core.js";

const $ = (id) => document.getElementById(id);

async function main() {
  ["yield", "journal-list", "band-figures"].forEach((id) => showState($(id), "loading", "Loading…"));
  let cfg, ev, sample;
  try {
    [cfg, ev, sample] = await Promise.all([loadJSON("data/research-status.json"), loadJSON("data/evidence.json"),
      loadJSON("data/review-sample.json")]);
  } catch (e) {
    ["yield", "journal-list", "band-figures"].forEach((id) => showState($(id), "error", `The review data could not be loaded. ${e.message}.`));
    return;
  }
  const status = makeStatus(cfg);
  const A = ev.studyA;
  challenge(status, A);
  bands(status, A);
  fairBars();
  await journal(status, cfg, sample);
}

// ---------------------------------------------------------------- fair comparison bars: width from the figure text itself
function fairBars() {
  const set = () => document.querySelectorAll(".fair__row").forEach((r) => {
    const v = parseFloat(r.querySelector(".fair__v strong")?.textContent);
    const i = r.querySelector(".fair__bar i");
    if (i && Number.isFinite(v)) i.style.width = `${v}%`;
  });
  set(); setTimeout(set, 800);   // figures.js may fill the numbers after this script runs
}

// ---------------------------------------------------------------- challenge
function challenge(status, A) {
  const out = $("yield");
  showState(out, "empty", "Pick one to see what the held-out study found.");
  const top = A.review_bands.review_first, pop = A.review_population;
  const yieldsApproved = status.approved("attention_yield_comparison");
  const show = (kind) => {
    out.textContent = "";
    const p = document.createElement("p");
    p.className = "yield__line";
    if (kind === "uniform") {
      p.innerHTML = `Without prioritising, the activities you pick are a cross-section of all of them. In the held-out study, <strong>${pop.with_error} of ${pop.activities}</strong> finished activities (${pct(pop.with_error / pop.activities, 1)}) had an error recorded by the study observer.`;
    } else {
      p.innerHTML = `Prioritising by task and duration, you start at the top of the order. In the held-out study, <strong>${top.n_error} of ${top.n}</strong> activities in the top tenth (${pct(top.rate, 1)} ${ci(top.ci95, 1)}) had an error recorded by the study observer.`;
    }
    out.appendChild(p);
    const q = document.createElement("p");
    q.className = "yield__line yield__line--quiet";
    if (yieldsApproved) {
      const per10 = { uniform: 10 * pop.with_error / pop.activities, ranked: 10 * top.rate }[kind];
      q.textContent = `About ${per10.toFixed(1)} of every 10 activities reviewed. Illustrative calculation from aggregate study results, not an observed caregiver outcome.`;
    } else {
      q.textContent = kind === "uniform"
        ? `For comparison, the top tenth of the prioritised order: ${top.n_error} of ${top.n} (${pct(top.rate, 1)} ${ci(top.ci95, 1)}). Two frozen figures side by side; no ratio between them is claimed.`
        : `For comparison, without prioritising: ${pop.with_error} of ${pop.activities} (${pct(pop.with_error / pop.activities, 1)}). Two frozen figures side by side; no ratio between them is claimed.`;
    }
    out.appendChild(q);
    const s = document.createElement("p");
    s.className = "source";
    s.textContent = "Source: docs/final-results.md §1.7, frozen held-out results.";
    out.appendChild(s);
  };
  document.querySelectorAll('input[name="challenge"]').forEach((r) => r.addEventListener("change", () => show(r.value)));
  const restored = document.querySelector('input[name="challenge"]:checked');   // browsers restore form state on reload
  if (restored) show(restored.value);
}

// ---------------------------------------------------------------- frozen band figures (one decimal, as in the canonical table)
export const BAND_PLAIN = { review_first: "Review first", review_next: "Review next", routine: "Review later" };
function bands(status, A) {
  const out = $("band-figures");
  if (!status.approved("review_bands_holdout")) { showState(out, "unavailable", "These figures are not available."); return; }
  out.textContent = "";
  for (const key of ["review_first", "review_next", "routine"]) {
    const b = A.review_bands[key];
    const d = document.createElement("div");
    d.className = `band band--${key}`;
    d.innerHTML = `
      <p class="band__who">${bandGlyph(key)}${BAND_PLAIN[key]} <span>${b.label} of the order</span></p>
      <p class="band__big"><span class="figure-num">${pct(b.rate, 1)}</span></p>
      <div class="meter" role="img" aria-label="${pct(b.rate, 1)} of ${b.n} activities had an error recorded by the study observer">
        <span style="width:${(100 * b.rate).toFixed(1)}%"></span><i style="left:${(100 * b.ci95[0]).toFixed(1)}%;width:${(100 * (b.ci95[1] - b.ci95[0])).toFixed(1)}%"></i></div>
      <p class="ci">${b.n_error} of ${b.n} had an error recorded by the study observer · 95% CI ${ci(b.ci95, 1)}</p>`;
    out.appendChild(d);
  }
  $("band-source").textContent = "Held-out study: people the model had not been trained on. Source: docs/final-results.md §1.7. The bar is the observed share; the band behind its end is the 95% interval from a bootstrap that resamples participants.";
  const r = A.review_bands.routine;
  $("routine-figure").textContent = `In the held-out study, ${r.n_error} of the ${r.n} activities in the bottom 70% of the order still had an error recorded by the study observer (${pct(r.rate, 1)} ${ci(r.ci95, 1)}).`;
}

// ---------------------------------------------------------------- review list
const SHORT = { within: "Within usual duration range", below: "Shorter than usual", above: "Longer than usual", unavailable: "No usual range" };
async function journal(status, cfg, sample) {
  const list = $("journal-list");
  const acts = sample.activities;
  if (!acts || !acts.length) { showState(list, "empty", "No activities to review."); return; }
  $("sample-rule").textContent = `How these activities were chosen: ${sample.rule} ${sample.ranking} ${sample.band_meaning}`;
  $("sample-privacy").textContent = `Privacy: ${sample.privacy}`;
  list.textContent = "";
  const maxDur = Math.max(...acts.map((a) => Math.max(a.duration_s, (a.typical_duration_range_s || [0, 0])[1])));
  acts.slice().sort((x, y) => x.sample_rank - y.sample_rank).forEach((a) => list.appendChild(entry(a, maxDur)));

  const apply = (share) => {
    const k = budgetCount(share, acts.length);
    [...list.children].forEach((li, i) => (li.hidden = i >= k));
    $("journal-count").textContent = `Reviewing ${k} of ${acts.length} activities`;
    const rest = $("journal-rest");
    rest.hidden = k >= acts.length;
    rest.textContent = k >= acts.length ? "" : `${acts.length - k} lower-ranked activities are not in today's review. They are not confirmed error-free.`;
  };
  document.querySelectorAll('input[name="budget"]').forEach((r) => r.addEventListener("change", () => apply(+r.value)));
  apply(+document.querySelector('input[name="budget"]:checked').value);
}

function entry(a, maxDur) {
  const li = document.createElement("li");
  li.className = `pq__item pq__item--${a.priority_band}`;
  const [lo, hi] = a.typical_duration_range_s;
  const x = (s) => (100 * s / (maxDur * 1.05)).toFixed(2);
  const cmp = compareToRange(a.duration_s, a.typical_duration_range_s);
  li.innerHTML = `
    <span class="pq__rank" aria-hidden="true">${String(a.sample_rank).padStart(2, "0")}</span>
    <div class="pq__main">
      <h2 class="pq__task"><span class="visually-hidden">Number ${a.sample_rank}: </span><span class="pq__title"></span></h2>
      <p class="pq__dur"><span class="pq__band pq__band--${a.priority_band}">${bandGlyph(a.priority_band)}${BAND_LABEL[a.priority_band] || ""}</span> <span class="pq__durv">${duration(a.duration_s)}</span> <span class="pq__lab">· ${SHORT[cmp]}</span></p>
    </div>
    <div class="durbar" role="img" aria-label="Recorded duration ${duration(a.duration_s)}; usual duration range ${duration(lo)} to ${duration(hi)}">
      <span class="durbar__range" style="left:${x(lo)}%;width:${(x(hi) - x(lo)).toFixed(2)}%"></span>
      <span class="durbar__mark" style="left:${x(a.duration_s)}%"></span>
    </div>
    <a class="pq__why" href="explain.html?activity=${encodeURIComponent(a.key)}">Why this one?<span class="visually-hidden"> Number ${a.sample_rank}</span></a>`;
  li.querySelector(".pq__title").textContent = a.task_title.replace(/\.$/, "");
  return li;
}

main();
