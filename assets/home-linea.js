/* Homepage: the observer test. The hero notes and the product views are written into index.html from the approved
   data files (data/longitudinal-demo-v3.json, data/review-sample.json); figures come from figures.js. */
import { loadJSON } from "./core.js";

/* 02 Signature interaction: the observer's record is written into the page only when the visitor presses Reveal
   (never on scroll), from the same file the Replay page plays (data/replay-example.json). Hide removes it again. */
const clockText = (s) => { const m = Math.floor(s / 60), r = s - m * 60; return `${m}:${r.toFixed(1).padStart(4, "0")}`; };
function signature() {
  const btn = document.getElementById("sig-reveal"), veil = document.getElementById("sig-veil"), out = document.getElementById("sig-result");
  if (!btn || !out) return;
  const data = loadJSON("data/replay-example.json");
  btn.addEventListener("click", async () => {
    const open = btn.getAttribute("aria-expanded") !== "true";
    btn.setAttribute("aria-expanded", String(open));
    btn.querySelector(".m-btn__label").textContent = open ? "Hide the observer's record" : "Reveal what the observer recorded";
    out.textContent = "";
    if (open) {
      let ex;
      try { ex = await data; } catch (e) { out.textContent = "The observer's record could not be loaded."; out.hidden = false; return; }
      const P = ex.observer_first_prompt_s, mmss = `${Math.floor(P / 60)}:${String(Math.floor(P % 60)).padStart(2, "0")}`;
      const big = document.createElement("p"); big.className = "sig__result-big"; big.id = "sig-result-big"; big.textContent = `One prompt, at ${clockText(P)}`;
      const line = document.createElement("p"); line.className = "sig__result-line"; line.textContent = `At ${mmss}, the experimenter gave the first prompt. The sensor record alone cannot establish why.`;
      const go = document.createElement("a"); go.className = "m-btn-2"; go.href = "replay.html"; go.innerHTML = '<span class="m-btn__label">Watch the full recording</span>';
      const p = document.createElement("p"); p.append(go);
      out.append(big, line, p);
    }
    veil.hidden = open;
    out.hidden = !open;
    if (open) out.focus({ preventScroll: true });
  });
}
signature();
