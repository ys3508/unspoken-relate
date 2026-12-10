/* Record replay (Replay page): plays a genuine development recording over the documented floor plan.
   Default: the Study B example (data/replay-example.json), with the observer reveal.
   ?activity=rNN: a curated activity from the Prioritize review list (data/review-sample.json). Its export has no observer
   annotation and no live model score, so the page says so instead of showing a reveal.
   ?ev=N (with ?activity): opens the event list at event N and moves the replay there. */
(function () {
  "use strict";
  const $ = (id) => document.getElementById(id);
  const SVGNS = "http://www.w3.org/2000/svg";
  const reduceMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;

  const fmt = (s) => {
    const m = Math.floor(s / 60), r = s - m * 60;
    return `${m}:${r.toFixed(1).padStart(4, "0")}`;
  };
  const fmtLong = (s) => {
    const m = Math.floor(s / 60), r = Math.round(s - m * 60);
    return m ? `${m}\u00a0min ${r}\u00a0s` : `${r}\u00a0s`;   // no-break space keeps the number with its unit
  };
  const el = (tag, attrs = {}, parent) => {
    const n = document.createElementNS(SVGNS, tag);
    for (const [k, v] of Object.entries(attrs)) n.setAttribute(k, v);
    if (parent) parent.appendChild(n);
    return n;
  };

  const params = new URLSearchParams(location.search);
  const actKey = params.get("activity");
  const getJSON = (u) => fetch(u).then((r) => { if (!r.ok) throw new Error(`${u} is unavailable`); return r.json(); });
  const setStage = (msg, kind) => {
    const n = $("replay-state");
    if (!n) return;
    n.hidden = !msg; n.textContent = msg || ""; n.className = `state state--${kind || "loading"}`;
    n.setAttribute("role", kind === "error" ? "alert" : "status");
  };
  setStage("Loading the recording…");
  const exP = actKey
    ? getJSON("data/review-sample.json").then((d) => {
        const a = d.activities.find((x) => x.key === actKey);
        if (!a) throw new Error(`No activity "${actKey}" in the review sample`);
        return { kind: "review", key: a.key, task: a.task, task_title: a.task_title, duration_s: a.duration_s,
                 timeline_ends_at: "task end", timeline: a.timeline, priority_band: a.priority_band,
                 sample_rank: a.sample_rank, n_sample: d.activities.length, rule: d.rule, ranking: d.ranking };
      })
    : getJSON("data/replay-example.json").then((ex) => Object.assign({ kind: "prompt" }, ex));
  Promise.all([exP, getJSON("data/sensor-layout.json")])
    .then(([ex, layout]) => {
      setStage(""); init(ex, layout);
      if (actKey) { const h = $("intro-title"); h.tabIndex = -1; h.focus({ preventScroll: true }); }
    })
    .catch((e) => {
      setStage(`The recording could not be loaded. ${e.message}. Try the default recording at replay.html.`, "error");
      document.querySelectorAll(".transport button, .transport input, #reveal").forEach((b) => (b.disabled = true));
    });

  function init(ex, layout) {
    const isReview = ex.kind === "review";
    const END = ex.timeline_ends_at === "first prompt" ? ex.observer_first_prompt_s : ex.duration_s;
    const events = ex.timeline.map(([t, s, m], i) => ({ i, t, s, m, info: layout.sensors[s] || null }));
    const panel = layout.panels.living;
    const placed = (info) => info && info.x != null && info.x >= panel.x && info.x <= panel.x + panel.w;

    // ---------- static text
    $("task-no").textContent = ex.task;
    $("task-title").textContent = ex.task_title;
    const facts = $("rp-facts");
    const fact = (b, rest) => { const li = document.createElement("li"); const n = document.createElement("b"); n.textContent = b; li.append(n, document.createTextNode(rest)); facts.appendChild(li); };
    fact(ex.task_title.replace(/\.$/, ""), ` · task ${ex.task}`);
    fact(String(events.length), " sensor events");
    if (!isReview) fact(ex.model.name.split(" ")[0], " model shown for comparison");
    if (isReview) { initReview(ex, events, END); }
    else {
    $("model-name").textContent = ex.model.name;
    $("intro-lede").textContent = `Watch what the home's sensors recorded while someone did one scripted task, ${ex.task_title.replace(/\.$/, "").toLowerCase()}: no camera, no microphone. Then reveal what an experimenter saw on video.`;
    $("about-rule").textContent = `A fixed rule chose it. First, the task whose events come most often from sensors with a documented location (here: ${ex.task_title}). Then, among that task's ${ex.selection.n_candidates} development recordings in which the observer issued a prompt, the one with the median time to the first prompt (number ${ex.selection.candidate_rank} of ${ex.selection.n_candidates}).`;
    $("about-model").textContent = `${ex.model.name} scores every 10 seconds from the task and the time elapsed only; it does not read the sensor events. It alerts at the first score at or above a threshold fixed in advance (about 10 unmatched alerts per 100 unprompted activities). The scores shown were produced by a model that did not train on this participant.`;
    $("about-provenance").textContent = `Source: ${ex.provenance}.`;
    }
    const undoc = events.filter((e) => !(e.info && (placed(e.info) || e.info.basis === "legend")));
    const undocIds = [...new Set(undoc.map((e) => e.s))];
    $("undoc-note").textContent = undoc.length
      ? `${undoc.length} of ${events.length} events come from sensors with no documented location (${undocIds.join(", ")}). They are listed but never placed on the plan.` : "";

    // ---------- plan
    const svg = $("plan");
    svg.setAttribute("viewBox", `${panel.x} ${panel.y} ${panel.w} ${panel.h}`);
    el("image", { href: layout.image.src, x: 0, y: 0, width: layout.image.width, height: layout.image.height, class: "plan__img" }, svg);
    const marks = {};
    for (const [id, info] of Object.entries(layout.sensors)) {
      if (!placed(info)) continue;
      const g = el("g", { "data-sensor": id }, svg);
      const pulse = el("circle", { cx: info.x, cy: info.y, r: 8, class: "s-pulse" }, g);
      const dot = el("circle", { cx: info.x, cy: info.y, r: info.kind === "motion" ? 9 : 6.5, class: info.kind === "motion" ? "s-motion" : "s-doc" }, g);
      el("title", {}, dot).textContent = `${info.label} (${id})`;
      const lab = el("text", { x: info.x + 13, y: info.y + 4, class: "s-label" }, g);
      lab.textContent = info.kind === "motion" ? info.label.replace("Motion sensor ", "") : info.label;
      marks[id] = { dot, lab, pulse };
    }
    // kitchen cupboard: legend only, no position drawn
    const legendIds = Object.entries(layout.sensors).filter(([, v]) => v.basis === "legend");
    const lb = el("g", { class: "legendbox", transform: "translate(746 176)" }, svg);
    el("rect", { x: 0, y: 0, width: 190, height: 40 + Math.ceil(legendIds.length / 2) * 30, rx: 8, class: "legendbox__bg" }, lb);
    el("text", { x: 12, y: 20, class: "legendbox__title" }, lb).textContent = "KITCHEN CUPBOARD";
    el("text", { x: 12, y: 34, class: "legendbox__note" }, lb).textContent = "plan legend only, no position drawn";
    legendIds.forEach(([id, info], k) => {
      const g = el("g", { class: "chip", transform: `translate(${12 + (k % 2) * 86} ${44 + Math.floor(k / 2) * 30})` }, lb);
      el("rect", { x: 0, y: 0, width: 80, height: 24, rx: 12 }, g);
      el("text", { x: 40, y: 16, "text-anchor": "middle" }, g).textContent = id;
      el("title", {}, g).textContent = `${info.label} (${id})`;
      marks[id] = { chip: g };
    });

    // ---------- lanes
    const pct = (t) => `${(100 * t / END).toFixed(3)}%`;
    const laneS = $("lane-sensor");
    const evTicks = events.map((e) => {
      const n = document.createElement("span");
      n.className = "tick-ev" + (e.info && e.info.kind === "documented" ? " is-doc" : "");
      n.style.left = pct(e.t);
      laneS.appendChild(n);
      return n;
    });
    const laneM = $("lane-model");
    for (const [t, sc] of (ex.ticks || [])) {
      if (t > END) continue;
      const b = document.createElement("span");
      b.className = "bar"; b.style.left = pct(t); b.style.height = `${Math.max(2, sc * 26)}px`;
      b.title = `${fmt(t)}: score ${sc.toFixed(2)}`;
      laneM.appendChild(b);
    }
    const alertT = ex.alert_s_at_10_per_100;
    if (alertT != null && alertT <= END) {
      const a = document.createElement("span"); a.className = "alert-mark"; a.style.left = pct(alertT); laneM.appendChild(a);
    }
    if (!isReview) $("model-note").textContent = alertT != null && alertT <= END
      ? `Bars: the model's score every 10 seconds, from the task and the time elapsed only. It alerted at ${fmt(alertT)}.`
      : "Bars: the model's score every 10 seconds, from the task and the time elapsed only. It raised no alert in the part shown.";

    // ---------- state and rendering
    let t = 0, playing = false, last = null, revealed = false;
    const initial = document.querySelector('.speed__opt[aria-checked="true"]');   // replay.html marks 4× as the default
    let speed = initial ? +initial.dataset.speed : 4;
    const scrub = $("scrub");
    scrub.max = END;
    const heads = [...document.querySelectorAll(".lane__head")];

    const area = (i) => {
      const p = Object.values(layout.panels).find((q) => i.x != null && i.x >= q.x && i.x <= q.x + q.w && i.y >= q.y && i.y <= q.y + q.h);
      return p ? p.name : "elsewhere in the apartment";
    };
    // Readable names first; the raw sensor ID is shown small, as a tag.
    const describe = (e) => {
      const i = e.info;
      if (!i) return { what: "Sensor event", caption: "Sensor event · location not documented", where: "Location not documented", id: `${e.s} · ${e.m}`, none: true };
      if (i.kind === "motion") {
        const what = e.m === "ON" ? "Movement detected" : "Movement stopped";
        const where = placed(i) ? area(i) : "Elsewhere in the apartment";
        return { what, caption: `${what} · ${where}`, where, id: e.s };
      }
      const verb = { OPEN: "opened", CLOSE: "closed", ON: "on", OFF: "off", ABSENT: "item taken out", PRESENT: "item put back" }[e.m];
      const what = verb ? `${i.label} ${verb}` : /^-?\d/.test(e.m) ? `${i.label} · reading ${(+e.m).toFixed(2)}` : `${i.label} · ${e.m.toLowerCase()}`;
      return { what, caption: what, where: i.basis === "legend" ? "Kitchen cupboard (plan legend)" : "Labelled on the floor plan", id: e.s };
    };

    function render(prevT) {
      $("clock").textContent = fmt(t);
      scrub.value = t;
      scrub.setAttribute("aria-valuetext", `${fmt(t)} elapsed`);
      heads.forEach((h) => (h.style.left = pct(t)));
      const past = events.filter((e) => e.t <= t + 1e-9);
      $("event-count").textContent = past.length;
      evTicks.forEach((n, k) => n.classList.toggle("is-past", events[k].t <= t));
      // sensor state at time t
      const lastBy = {};
      for (const e of past) lastBy[e.s] = e;
      for (const [id, mk] of Object.entries(marks)) {
        const e = lastBy[id];
        const on = !!e && (["ON", "OPEN"].includes(e.m) || (!["OFF", "CLOSE"].includes(e.m) && t - e.t < 3));
        if (mk.dot) { mk.dot.classList.toggle("is-on", on); mk.lab.classList.toggle("is-on", on && mk.dot.classList.contains("s-doc")); }
        if (mk.chip) mk.chip.classList.toggle("is-on", on);
      }
      if (!reduceMotion && prevT != null && t > prevT) {
        for (const e of events) if (e.t > prevT && e.t <= t && marks[e.s] && marks[e.s].pulse) {
          const p = marks[e.s].pulse; p.classList.remove("is-firing"); void p.getBBox(); p.classList.add("is-firing");
        }
      }
      // caption: the latest sensor event, in the layout's own words
      const cap = $("caption");
      if (cap) cap.textContent = past.length ? describe(past[past.length - 1]).caption : "No sensor event yet";
      // log
      const log = $("log");
      log.textContent = "";
      for (const e of past.slice(-3).reverse()) {
        const d = describe(e);
        const li = document.createElement("li");
        li.innerHTML = `<span class="log__t"></span><span><span class="log__what"></span><span class="log__where${d.none ? " log__where--none" : ""}"></span></span><span class="log__id"></span>`;
        li.querySelector(".log__t").textContent = fmt(e.t);
        li.querySelector(".log__id").textContent = d.id;
        li.querySelector(".log__what").textContent = d.what;
        li.querySelector(".log__where").textContent = d.where;
        log.appendChild(li);
      }
      $("end-note").hidden = !(t >= END - 1e-6);
    }

    function setPlaying(p) {
      playing = p;
      document.body.classList.toggle("is-playing", p);
      $("play").setAttribute("aria-label", p ? "Pause" : "Play");
      $("play-label").textContent = p ? "Pause" : "Play";
      $("log").setAttribute("aria-live", p ? "off" : "polite");
      if (p) { if (t >= END - 1e-6) seek(0); last = null; requestAnimationFrame(frame); }
    }
    function frame(ts) {
      if (!playing) return;
      if (last != null) {
        const prev = t;
        t = Math.min(END, t + ((ts - last) / 1000) * speed);
        render(prev);
        if (t >= END) { setPlaying(false); onEnd(); return; }
      }
      last = ts;
      requestAnimationFrame(frame);
    }
    function seek(v) { t = Math.max(0, Math.min(END, v)); render(null); }
    let onEnd = () => {};

    $("play").addEventListener("click", () => setPlaying(!playing));
    $("restart").addEventListener("click", () => { seek(0); setPlaying(true); });
    scrub.addEventListener("input", () => { seek(+scrub.value); });
    document.querySelectorAll(".speed__opt").forEach((b) => b.addEventListener("click", () => {
      speed = +b.dataset.speed;
      document.querySelectorAll(".speed__opt").forEach((o) => {
        o.setAttribute("aria-checked", String(o === b));
        o.tabIndex = o === b ? 0 : -1;          // roving tab stop: one stop for the radio group
      });
    }));
    document.querySelectorAll(".speed__opt").forEach((o) => (o.tabIndex = o.getAttribute("aria-checked") === "true" ? 0 : -1));
    document.querySelector(".speed").addEventListener("keydown", (ev) => {
      if (!["ArrowLeft", "ArrowRight"].includes(ev.key)) return;
      const opts = [...document.querySelectorAll(".speed__opt")];
      const k = opts.findIndex((o) => o.getAttribute("aria-checked") === "true");
      const n = opts[(k + (ev.key === "ArrowRight" ? 1 : opts.length - 1)) % opts.length];
      n.click(); n.focus(); ev.preventDefault(); ev.stopPropagation();
    });
    document.addEventListener("keydown", (ev) => {
      const tag = (ev.target.tagName || "").toLowerCase();
      if (ev.altKey || ev.metaKey || ev.ctrlKey) return;
      if (ev.key === " " && !["button", "input", "a", "textarea"].includes(tag)) { setPlaying(!playing); ev.preventDefault(); return; }
      // Text-like inputs keep their keys; the scrubber uses the documented 1 s / 10 s steps instead of its 0.1 s native step.
      if ((tag === "input" && ev.target.id !== "scrub") || tag === "textarea") return;
      const step = ev.shiftKey ? 10 : 1;
      if (ev.key === "ArrowRight") { seek(t + step); ev.preventDefault(); }
      else if (ev.key === "ArrowLeft") { seek(t - step); ev.preventDefault(); }
      else if (ev.key === "Home") { seek(0); ev.preventDefault(); }
      else if (ev.key === "End") { seek(END); ev.preventDefault(); }
    });

    // ---------- every event as text (screen readers, and evidence links via ?ev=N)
    const tbody = $("allevents-body");
    events.forEach((e) => {
      const d = describe(e);
      const tr = document.createElement("tr");
      tr.id = `ev-${e.i}`;
      [fmt(e.t), e.s, d.what, d.where].forEach((v) => { const td = document.createElement("td"); td.textContent = v; tr.appendChild(td); });
      tbody.appendChild(tr);
    });
    $("allevents-count").textContent = `${events.length} events`;
    const evParam = params.get("ev");
    if (evParam != null && events[+evParam]) {
      const row = $(`ev-${+evParam}`);
      row.classList.add("is-cited");
      $("allevents").open = true;
      t = events[+evParam].t;
    }

    if (isReview) { render(null); return; }

    // ---------- observer reveal
    const obsTrack = $("lane-observer");
    const obsMark = document.createElement("span"); obsMark.className = "obs-mark"; obsMark.style.left = pct(ex.observer_first_prompt_s);
    const obsLabel = document.createElement("span"); obsLabel.className = "obs-label"; obsLabel.style.left = pct(ex.observer_first_prompt_s);
    obsLabel.textContent = `First prompt · ${fmt(ex.observer_first_prompt_s)}`;

    // ---------- observer content: written into the page only on reveal, removed again on hide
    function writeObserver() {
      const docEvents = events.filter((e) => e.info && (placed(e.info) || e.info.basis === "legend"));
      const groups = [];
      for (const e of docEvents) {
        const name = e.info.kind === "motion" ? `Motion sensor ${e.info.label.replace("Motion sensor ", "")}` : e.info.label;
        let g = groups.find((x) => x.name === name);
        if (!g) groups.push((g = { name, n: 0, first: e.t }));
        g.n++;
      }
      $("c-sensor-big").textContent = `${events.length} sensor events in ${fmtLong(END)}`;
      const ul = $("c-sensor-list");
      for (const g of groups) {
        const li = document.createElement("li");
        li.textContent = `${g.name}: ${g.n} event${g.n > 1 ? "s" : ""}, first at ${fmt(g.first)}`;
        ul.appendChild(li);
      }
      if (undoc.length) {
        const li = document.createElement("li");
        li.textContent = `${undoc.length} events from sensors with no documented location (${undocIds.join(", ")})`;
        ul.appendChild(li);
      }
      const P = ex.observer_first_prompt_s, mmss = `${Math.floor(P / 60)}:${String(Math.floor(P % 60)).padStart(2, "0")}`;
      $("c-observer-big").textContent = `One prompt, at ${fmt(P)}`;
      $("c-line").textContent = `At ${mmss}, the experimenter gave the first prompt. The sensor record alone cannot establish why.`;
      const after = ex.duration_s - ex.observer_first_prompt_s;
      $("c-observer-text").textContent = `This is the moment the experimenter stepped in. The recording on this page stops here. The task went on for another ${fmtLong(after)}; those events are not shown.`;
      const alerted = alertT != null && alertT <= ex.observer_first_prompt_s;
      $("c-model").textContent = alerted
        ? `The model, ${ex.model.name}, alerted at ${fmt(alertT)}, ${fmtLong(ex.observer_first_prompt_s - alertT)} before the prompt.`
        : `The model, ${ex.model.name}, did not alert before the prompt in this recording.`;
      $("c-observer-sub").textContent = "A prompt is an action the experimenter recorded. It is not a clinical judgement or a confirmed request for help.";
      $("c-model-big").textContent = alerted ? `Alert at ${fmt(alertT)}` : "No alert before the prompt";
      $("c-model-sub").textContent = `${ex.model.name} scores from the task and the time elapsed only. It does not read the sensor events.`;
      $("contrast-span").textContent = fmtLong(END);
      $("plan-observer-time").textContent = fmt(ex.observer_first_prompt_s);
      $("plan-observer-text").textContent = " The experimenter gave the first prompt";
    }
    function clearObserver() {
      ["c-sensor-big", "c-sensor-list", "c-observer-big", "c-observer-sub", "c-line", "c-observer-text", "c-model", "c-model-big", "c-model-sub", "contrast-span", "plan-observer-time", "plan-observer-text"].forEach((id) => { $(id).textContent = ""; });
    }

    function setRevealed(on, auto) {
      if (on === revealed) return;
      revealed = on;
      $("reveal").classList.remove("is-ready");
      $("rp-ready").hidden = true;
      $("reveal").setAttribute("aria-expanded", String(revealed));
      $("reveal").textContent = revealed ? "Hide the observer's record" : "Reveal what the observer recorded";
      $("observer-veil").hidden = revealed;
      if (revealed) { obsTrack.append(obsMark, obsLabel); } else { obsMark.remove(); obsLabel.remove(); }
      $("plan-frame").classList.toggle("is-observed", revealed);
      if (revealed) writeObserver(); else clearObserver();
      $("plan-observer").hidden = !revealed;
      $("contrast").hidden = !revealed;
      if (revealed) {
        setPlaying(false); seek(ex.observer_first_prompt_s);
        if (!auto) $("contrast").focus({ preventScroll: true });
        $("contrast").scrollIntoView({ behavior: reduceMotion ? "auto" : "smooth", block: "nearest" });
      }
    }
    $("reveal").addEventListener("click", () => setRevealed(!revealed, false));
    // When playback reaches the end of the recording on its own, the observer's record is revealed for comparison.
    onEnd = () => { if (!revealed) { $("rp-ready").hidden = false; $("reveal").classList.add("is-ready"); setTimeout(() => { if (!revealed && !playing && t >= END - 1e-6) setRevealed(true, true); }, reduceMotion ? 0 : 1400); } };

    render(null);
    // Autoplay only here: the visitor opened this page, the data is ready, and reduced motion is off.
    if (!reduceMotion && evParam == null) setTimeout(() => { if (!playing && !revealed && t === 0) setPlaying(true); }, 600);
  }

  // Curated review-list activity: no observer annotation and no live score in its export. Say so plainly.
  function initReview(ex, events, END) {
    const band = { review_first: "higher", review_next: "middle", routine: "lower" }[ex.priority_band];
    $("replay-kicker").textContent = "Behind the scenes · an activity from the review list";
    $("replay-source").innerHTML = "";
    const back = document.createElement("a"); back.href = "prioritize.html#journal"; back.textContent = "← Back to the review list";
    const def = document.createElement("a"); def.href = "replay.html"; def.textContent = "Default recording with the observer reveal";
    $("replay-source").append(back, def);
    $("model-name").textContent = "review priority";
    $("model-sub").textContent = "From the task and the full duration, after the activity ended. No live score.";
    $("model-note").textContent = `This activity has ${band} review priority: number ${ex.sample_rank} of ${ex.n_sample} in the journal. The priority comes from the task and the full duration after the activity ended; there is no live score to show.`;
    $("observer-veil").textContent = "No observer record is shown for this activity";
    $("reveal").hidden = true;
    $("rp-source").hidden = true;
    $("intro-lede").textContent = "The sensor record of one activity from the demo's review list. It has no observer record to reveal.";
    $("no-observer").hidden = false;
    const how = document.querySelector("#rp-how li:last-child");
    if (how) how.lastChild.textContent = " Remember: there is no observer record for this activity";
    const src = document.querySelector(".ws__source");
    if (src) { src.lastChild.textContent = ` One completed laboratory activity from the Prioritize review list (number ${ex.sample_rank} of ${ex.n_sample}).`; }
    $("about-rule").textContent = `This activity is in the Prioritize review sample. ${ex.rule}`;
    $("about-model").textContent = `${ex.ranking} The order says where to look first, not what happened.`;
    $("about-model-held").hidden = true;
    $("about-provenance").textContent = "Source: CASAS development recording (tasks 1–8), trimmed to the task window, times relative to task start. The site removes the hashed ID and rounds the duration to whole seconds.";
  }
})();
