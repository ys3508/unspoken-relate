/* Old addresses keep working after the restructures (2026-12-03, 2026-12-05):
   explain.html#intro-title | #replay | #allevents, or explain.html?…&ev=N  ->  replay.html (the replay moved there)
   index.html?activity=rNN[&ev=N] (the former Home Replay)                   ->  replay.html?activity=rNN[&ev=N]
   care-review.html[#…]                                                      ->  prioritize.html[#…] */
(function () {
  var p = location.pathname, q = location.search, h = location.hash;
  if (/care-review\.html$/.test(p)) location.replace("prioritize.html" + q + h);
  else if (/explain\.html$/.test(p)) {
    if (/^#(intro-title|replay|allevents|about)$/.test(h) || /[?&]ev=/.test(q)) location.replace("replay.html" + q + (h === "#allevents" || h === "#about" ? h : ""));
  }
  else if (/[?&]activity=/.test(q)) location.replace("replay.html" + q + h);
})();
