// The public repository address and the video address, kept in this one file. Pages carry data-repo="<path>" on
// repository links (empty for the repository root), data-repo-clone on the clone address and data-video on the video
// link; web/scripts/bake_figures.mjs writes the addresses into the HTML from here. After the repository move
// (plan step 0), change REPO or REF here and run: node web/scripts/bake_figures.mjs
export const REPO = "https://github.com/ys3508/Unspoken";
// Branch that holds the public-release candidate; file links point to it. Every path must be listed in
// closeout/release_allowlist.tsv (checked by web/tests/test_site.py).
export const REF = "main";
// Video address. Empty: the "Watch the film" links stay hidden. Since 2026-12-06 it points at the film section on the
// homepage, which plays one self-hosted file (web/public/video/). Never a player from a video platform.
export const VIDEO = "#film";
// Author line and Devpost address for the homepage footer, supplied by the owner. Empty: hidden.
export const AUTHOR = "";
export const DEVPOST = "";
export const repoHref = (path) => (path ? `${REPO}/blob/${REF}/${path}` : REPO);
