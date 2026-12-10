/* Demo tabs (Notice, Prioritize, Explain, Replay). The data-seam note on Prioritize is shown once per visit: on the first arrival
   at Prioritize in this browser session. Without JavaScript, or without session storage, it simply stays visible. */
(function () {
  "use strict";
  var seam = document.getElementById("ws-seam");
  if (!seam) return;
  var KEY = "unspoken-seam-seen";
  try {
    if (sessionStorage.getItem(KEY)) seam.hidden = true;
    else sessionStorage.setItem(KEY, "1");
  } catch (e) { /* storage unavailable: keep the note visible */ }
  var close = document.getElementById("ws-seam-close");
  if (close) close.addEventListener("click", function () {
    seam.hidden = true;
    var cur = document.querySelector(".ws__tabs [aria-current]"); if (cur) cur.focus();
  });
})();
