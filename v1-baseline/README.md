# Unspoken V1 inheritance baseline

This directory is a read-only source snapshot for V2 frontend development.

- Local source repository: `/Users/sissi/Desktop/Unspoken`
- Source branch/worktree: `homepage-film`
- Source commit: `4f9949a345dfd35ba0d1b60cd2bd60d9675564d9`
- Deployed GitHub Pages commit: `6adb3dbeb094169b587a8aabf2c2a75dcfbacf04`
- Runtime source: `web/public/`
- Design, build and test source: `web/`

The snapshot also contains the root-level inputs required by the V1 export and verification scripts: the approved interface data, aggregate holdout result, Phase 2 result, published result documents, release allowlist, floor plan, and the public longitudinal handoff artifacts. They are copied from the same local V1 checkout; V2 code must not write back to that checkout.

`../frontend/` began as an exact copy of `web/public/`. V2 additions live there. Existing V1 files may receive narrowly scoped integration changes such as a V2 navigation entry, but the baseline in this directory remains unchanged for regression comparison.
