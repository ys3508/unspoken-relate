# Unspoken V2 visual prototype

This is a zero-build, zero-dependency product-design prototype for review before frontend implementation. It is not connected to the Python engine. Every scenario value is visibly labelled as a synthetic illustrative preview.

## Run

From the repository root:

```bash
python3 -m http.server 4173 --directory frontend-prototype
```

Then open <http://localhost:4173/#overview>.

## Review routes

- `#overview` — household understanding, coverage-aware floor plan, meaningful change, known/unknown separation.
- `#memory` — reference and candidate baselines, missing-not-zero encoding, eligibility, selected-day explanation.
- `#investigation` — core three-part workspace, task-oriented evidence graph, revision history, TRACE receipt drawer.
- `#research` — scientific boundaries and V1 archive link.

## Prototype boundaries

- No inference is computed in the browser.
- Hypothesis labels are layout examples, not engine output.
- Next Best Evidence and Add Evidence are unavailable until versioned backend contracts exist.
- The graph is a layout example and must be replaced with actual graph nodes, relationships, directions, roles, and versions.
- There is no fallback from engine mode to preview fixtures in the proposed architecture.

## V1 design source

Brand continuity is based on the public V1 site at <https://ys3508.github.io/Unspoken/> and its `gh-pages` source at commit `6adb3db`. Reused direction: Instrument Serif and Inter, forest/cream/sage palette, editorial typography, pill navigation, plain-language evidence boundaries, warm domestic presentation, and the “Hear what they don’t say” brand. The prototype references V1’s self-hosted font files by public URL and has system fallbacks. No V1 research data is copied into this prototype.
