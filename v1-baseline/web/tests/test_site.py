"""Static checks for the website. Run from the repository root:

    .venv/bin/python -m unittest web.tests.test_site -v      (or: python3 web/tests/test_site.py)

Checks: data provenance (every transcribed number appears in docs/final-results.md; exports are reproducible),
privacy (no identifiers, diagnosis, paths or secrets in anything served), research-status gating,
links and basic accessibility markup. No network, no browser.
"""
import html.parser
import importlib.util
import json
import os
import re
import sys
import tempfile
import unittest
import warnings

warnings.simplefilter("ignore", ResourceWarning)

WEB = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
ROOT = os.path.dirname(WEB)
PUB = os.path.join(WEB, "public")
FINAL = os.path.join(ROOT, "docs", "final-results.md")
PAGES = ["index.html", "replay.html", "notice.html", "prioritize.html", "explain.html", "limits.html", "evidence.html", "care-review.html"]


def load_export():
    spec = importlib.util.spec_from_file_location("export_site_data", os.path.join(WEB, "scripts", "export_site_data.py"))
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def served_files():
    for d, _, fs in os.walk(PUB):
        for f in fs:
            yield os.path.join(d, f)


class Page(html.parser.HTMLParser):
    def __init__(self):
        super().__init__()
        self.links, self.h1, self.imgs_no_alt, self.ids, self.lang, self.title = [], 0, [], [], None, False

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "html":
            self.lang = a.get("lang")
        if tag == "h1":
            self.h1 += 1
        if tag == "title":
            self.title = True
        if tag == "img" and not a.get("alt"):
            self.imgs_no_alt.append(a.get("src"))
        if "id" in a:
            self.ids.append(a["id"])
        for k in ("href", "src"):
            if a.get(k):
                self.links.append(a[k])


class Provenance(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.final = open(FINAL, encoding="utf-8").read()
        cls.ex = load_export()

    def section(self, sec):
        """Text of a '### sec' or '## sec' section of docs/final-results.md."""
        m = re.search(rf"^#+ {re.escape(sec)}\b.*?(?=^#+ \d)", self.final, re.S | re.M)
        self.assertIsNotNone(m, f"section {sec} not found")
        return m.group(0)

    def test_study_a_methods_transcribed_from_1_2(self):
        s = self.section("1.2")
        for mid, _f, _d, sens, ci, alerts, missed in self.ex.TRANSCRIBED["studyA_methods_at_10"]["rows"]:
            row = re.search(rf"^\| \**{re.escape(mid)}\** \|.*$", s, re.M)
            self.assertIsNotNone(row, mid)
            self.assertIn(f"{sens:.3f} / {alerts:.1f}", row.group(0).replace("**", ""), mid)
            self.assertIn(f"{missed:.3f}", row.group(0), mid)
            if mid != "M0":
                self.assertIn(f"| {mid} | [{ci[0]:.3f}, {ci[1]:.3f}] |", s, mid)
        self.assertIn("0.248 [0.175, 0.322]", self.section("1.1"))

    def test_study_b_methods_transcribed_from_2_1(self):
        s = self.section("2.1")
        for mid, _f, _d, sens, ci, alerts in self.ex.TRANSCRIBED["studyB_methods_at_10"]["rows"]:
            row = re.search(rf"^\| \**{re.escape(mid)}\** \|.*$", s, re.M)
            self.assertIsNotNone(row, mid)
            self.assertIn(f"{sens:.3f} [{ci[0]:.3f}, {ci[1]:.3f}] / {alerts:.1f}", row.group(0).replace("**", ""), mid)

    def test_counts_transcribed(self):
        a = self.ex.TRANSCRIBED["studyA_counts"]
        self.assertIn(f"{a['positives']} error-positive and {a['error_free']} error-free activities, {a['persons']} persons", self.final)
        self.assertIn(f"| Median detection delay (s) | 324 | {a['median_detection_delay_s']} |", self.final)
        b = self.ex.TRANSCRIBED["studyB_counts"]
        self.assertIn(f"{b['persons']} persons: {b['prompted']} prompted, {b['unprompted']} unprompted", self.final)
        self.assertIn(f"All {b['hits']} P1 hits are in task 9", self.final)
        self.assertIn(f"({b['task9_hits']} of {b['task9_prompted']})", self.final)
        s = self.ex.TRANSCRIBED["llm_spend_usd"]
        self.assertIn(f"Total project LLM spend:** USD {s['total']:.2f}", self.final)

    def test_exports_are_reproducible(self):
        with tempfile.TemporaryDirectory() as tmp:
            old = self.ex.OUT
            try:
                self.ex.OUT = tmp
                self.ex.main()
            finally:
                self.ex.OUT = old
            for name in ("evidence.json", "review-sample.json"):
                with open(os.path.join(tmp, name)) as a, open(os.path.join(PUB, "data", name)) as b:
                    self.assertEqual(json.load(a), json.load(b), f"{name} differs from a fresh export")

    def test_band_counts_add_up(self):
        e = json.load(open(os.path.join(PUB, "data", "evidence.json")))
        bands = e["studyA"]["review_bands"]
        self.assertEqual(sum(b["n"] for b in bands.values()), 460)
        self.assertEqual(sum(b["n_error"] for b in bands.values()), 133)
        for b in bands.values():
            self.assertAlmostEqual(b["n_error"] / b["n"], b["rate"], places=9)


class LongitudinalProvenance(unittest.TestCase):
    """data/longitudinal-results.json: the approved aggregate (handoff public/aggregate.json), nothing per household."""

    def setUp(self):
        with open(os.path.join(PUB, "data", "longitudinal-results.json")) as f:
            self.lg = json.load(f)
        sys.path.insert(0, os.path.join(ROOT, "web", "scripts"))
        import export_longitudinal
        self.ex = export_longitudinal

    def test_reproducible_from_approved_aggregate(self):
        if not os.path.exists(self.ex.HANDOFF):
            self.skipTest("longitudinal handoff ZIP is not in this checkout (it is never committed)")
        self.assertEqual(self.ex.build(), self.lg)

    def test_consistent_with_formal_run(self):
        if not os.path.exists(self.ex.FORMAL_RESULTS):
            self.skipTest("formal results not in this checkout")
        with open(self.ex.FORMAL_RESULTS) as f:
            r = json.load(f)
        is_ = self.lg["primary"]["interval_score"]
        self.assertAlmostEqual(is_["diff"], r["primary_delta"]["mean"], places=3)
        self.assertAlmostEqual(is_["ci95"][0], r["primary_delta"]["ci95"][0], places=3)
        gap = self.lg["secondary"]["abs_calibration_gap_pp"]
        self.assertAlmostEqual(gap["m0"], 100 * r["secondary_arm_means"]["m0_abs_coverage_gap"]["mean"], places=2)
        self.assertEqual(self.lg["common_activities"], r["qc_counts"]["common_analyzed"])

    def test_aggregates_only(self):
        text = json.dumps(self.lg)
        self.assertNotRegex(text, r"\bhh\d+", "household identifier in export")
        self.assertNotRegex(text, r"\d{4}-\d{2}-\d{2}", "calendar date in export")
        self.assertEqual(self.lg["provenance"]["tag"], "longitudinal-protocol-v1")

    def test_values_presented_on_the_site(self):
        """The figures in the owner's final integration decision (2026-12-03)."""
        lg = self.lg
        self.assertEqual(lg["households"], 28)
        self.assertEqual(lg["common_activities"], 85801)
        is_ = lg["primary"]["interval_score"]
        self.assertEqual((is_["m0"], is_["m1"], is_["diff"], is_["ci95"]), (4.035, 3.522, -0.513, [-0.672, -0.373]))
        self.assertEqual(lg["primary"]["households_point_estimate_favouring_personal"], 28)
        self.assertIs(lg["primary"]["individual_significance_established"], False)
        gap = lg["secondary"]["abs_calibration_gap_pp"]
        self.assertEqual((gap["m0"], gap["m1"], gap["diff"], gap["ci95"]), (5.29, 1.63, -3.65, [-4.95, -2.35]))
        self.assertEqual(lg["household_category"], {"comparisons": 278, "unfavourable_to_personal": 61})
        self.assertIsNone(lg["derived"]["ci95"], "the derived relative difference has no CI")
        lo, hi = lg["secondary"]["flags_per_week"]["ci95"]
        self.assertTrue(lo < 0 < hi, "weekly flag CI includes zero: no conclusive reduction")


class NoticeData(unittest.TestCase):
    """Synthetic scenario kept apart from results; restricted handoff material never served."""

    def test_synthetic_scenario_is_labelled_and_separate(self):
        with open(os.path.join(PUB, "data", "notice-synthetic.json")) as f:
            syn = json.load(f)
        self.assertEqual(syn["data_kind"], "synthetic_illustration")
        self.assertIn("synthetic", syn["label"].lower())
        self.assertIn("Not derived from any household record", syn["provenance"])
        with open(os.path.join(PUB, "assets", "notice.js")) as f:
            self.assertIn('"Illustrative synthetic scenario. Research findings are based on real CASAS data."', f.read())
        with open(os.path.join(PUB, "assets", "figures.js")) as f:
            self.assertNotIn("notice-synthetic", f.read(), "results must never read the synthetic file")

    def test_synthetic_file_reproducible(self):
        sys.path.insert(0, os.path.join(ROOT, "web", "scripts"))
        import make_notice_synthetic as m
        with open(os.path.join(PUB, "data", "notice-synthetic.json")) as f:
            self.assertEqual(m.build(), json.load(f))

    def test_restricted_handoff_material_never_served(self):
        names = {os.path.basename(p) for p in served_files()}
        for bad in ("demo.json", "aggregate.json", "INTERNAL_HANDOFF.md", "README.md", "longitudinal-website-handoff.zip",
                    "longitudinal-website-public-v2.zip", "longitudinal-website-public-v3.zip"):
            self.assertNotIn(bad, names)
        for path in served_files():
            self.assertNotIn("review_only", path)

    def test_v3_public_members_served_verbatim(self):
        """The real Notice day and its attribution are the approved v3 public/ members, byte for byte."""
        sys.path.insert(0, os.path.join(ROOT, "web", "scripts"))
        import export_longitudinal as ex
        if not os.path.exists(ex.HANDOFF):
            self.skipTest("v3 public handoff ZIP not in this checkout (it is never committed)")
        for member, raw in ex.verbatim().items():
            with open(os.path.join(PUB, "data", ex.VERBATIM[member]), "rb") as f:
                self.assertEqual(f.read(), raw, member)

    def test_v3_day_has_only_rounded_fields(self):
        with open(os.path.join(PUB, "data", "longitudinal-demo-v3.json"), encoding="utf-8") as f:
            text = f.read()
        self.assertNotRegex(text, r"\d{2}:\d{2}:\d{2}", "no exact timestamps")
        self.assertNotRegex(text, r"\d+\.\d{2,} min", "durations at one decimal")
        d = json.loads(text)
        self.assertEqual(len(d["episodes"]), 22)
        self.assertEqual([e["order"] for e in d["episodes"]], list(range(1, 23)))


class Privacy(unittest.TestCase):
    PATTERNS = {
        "CASAS participant id": re.compile(r"\bCA\d{3}\b"),  # P001 is also a sensor ID, so P-numbers are not pattern-checked
        "16-hex hashed id": re.compile(r"\b(?=[0-9a-f]*[a-f])[0-9a-f]{16}\b"),
        "diagnosis field": re.compile(r"diag(nosis)?_?(group|code)|codes_1_2", re.I),
        "filesystem path": re.compile(r"/Users/|/private/tmp|C:\\\\"),
        "salt or key": re.compile(r"id_salt|UNSPOKEN_ANTHROPIC_KEY|sk-ant-", re.I),
        "holdout per-person file": re.compile(r"per_instance_|retro_scores|llm_results\.jsonl|holdout_fold"),
    }

    def test_no_identifiers_or_secrets_in_served_files(self):
        for path in served_files():
            if path.endswith((".jpg", ".png", ".woff2", ".mp4")):
                continue
            text = open(path, encoding="utf-8").read()
            for name, rx in self.PATTERNS.items():
                m = rx.search(text)
                self.assertIsNone(m, f"{name} in {os.path.relpath(path, WEB)}: {m.group(0) if m else ''}")

    def test_review_sample_has_no_ids_and_is_development_only(self):
        s = json.load(open(os.path.join(PUB, "data", "review-sample.json")))
        self.assertIn("Not holdout", s["label"])
        self.assertLessEqual(len(s["activities"]), 24, "the curated sample must stay small (redistribution option B)")
        allowed = {"key", "sample_rank", "task", "task_title", "duration_s", "typical_duration_range_s", "review_score",
                   "priority_band", "band_development_error_rate", "n_events", "timeline"}
        for a in s["activities"]:
            self.assertEqual(set(a), allowed)
            self.assertTrue(re.fullmatch(r"r\d{2}", a["key"]))
            self.assertIsInstance(a["duration_s"], int)

    def test_no_full_participant_export_served(self):
        names = {os.path.basename(p) for p in served_files()}
        self.assertFalse(names & {"studyA_activities.json", "studyB_activities.json", "results.json"})
        for p in served_files():
            if os.path.relpath(p, PUB) == os.path.join("video", "unspoken-film.mp4"):
                continue  # the homepage film; its size is checked in test_no_embedded_media_and_replay_defaults_to_4x
            self.assertLess(os.path.getsize(p), 1_500_000, f"{p} is large; is it a full export?")


class StatusGating(unittest.TestCase):
    def setUp(self):
        self.cfg = json.load(open(os.path.join(PUB, "data", "research-status.json")))

    def test_statuses_are_known(self):
        known = set(self.cfg["status_labels"])
        for k, v in self.cfg["items"].items():
            self.assertIn(v["status"], known, k)
        self.assertIn(self.cfg["explanation"]["state"], (1, 2, 3))

    def test_unapproved_items_are_not_marked_approved(self):
        items = self.cfg["items"]
        for k in ("explanation_trace_e3", "explanation_e0", "external_validation", "human_decision_experiment",
                  "caregiver_interviews", "clinical_effectiveness", "usability_observations",
                  "notice_switching_rule"):
            self.assertNotIn(items[k]["status"], ("frozen_approved", "approved_for_integration"), k)
        if self.cfg["explanation"]["state"] > 1:
            key = {2: "explanation_e0", 3: "explanation_trace_e3"}[self.cfg["explanation"]["state"]]
            self.assertEqual(items[key]["status"], "approved_for_integration")

    def test_gated_numbers_not_hard_coded(self):
        """Per-ten yields and the ratio stay out of page source while their status is pending."""
        if self.cfg["items"]["attention_yield_comparison"]["status"] in ("frozen_approved", "approved_for_integration"):
            self.skipTest("approved")
        for f in PAGES + ["assets/care-review.js"]:
            text = open(os.path.join(PUB, f), encoding="utf-8").read()
            for bad in ("2.25", "6.5 of every", "2.9 of every", "≈13.3", "times as many"):
                self.assertNotIn(bad, text, f"{bad} in {f}")

    def test_no_notice_day_shipped_unless_approved(self):
        """The real day is served only while notice_demo_day is approved."""
        if self.cfg["items"]["notice_demo_day"]["status"] != "approved_for_integration":
            self.assertFalse(os.path.exists(os.path.join(PUB, self.cfg["notice"]["file"])), "Notice day file present but not approved")

    def test_longitudinal_results_only_if_approved(self):
        if self.cfg["items"]["longitudinal_results"]["status"] not in ("frozen_approved", "approved_for_integration"):
            self.assertFalse(os.path.exists(os.path.join(PUB, "data", "longitudinal-results.json")))

    def test_unsanitized_demo_never_served(self):
        """formal/demo.json carries a household id, a calendar date and exact timestamps: never in public/."""
        for path in served_files():
            with open(path, encoding="utf-8", errors="ignore") as fh:
                text = fh.read()
            self.assertNotRegex(text, r"\bhh1\d\d\b", path)
            self.assertNotIn("2012-05-20", text, path)

    def test_no_explanation_files_shipped_unless_approved(self):
        for key, fname in (("explanation_e0", "explanations-e0.json"), ("explanation_trace_e3", "explanations-e3.json")):
            if self.cfg["items"][key]["status"] != "approved_for_integration":
                self.assertFalse(os.path.exists(os.path.join(PUB, "data", fname)), f"{fname} present but {key} not approved")


class TaskProportions(unittest.TestCase):
    """Explain's per-task development proportions: exported from data/phase2/results.json, checked against
    docs/phase2-report.md section 3.2 (positives / error-free / persons; denominator = persons)."""

    def test_matches_phase2_report_and_is_reproducible(self):
        with open(os.path.join(PUB, "data", "task-proportions.json"), encoding="utf-8") as fh:
            served = json.load(fh)
        spec = importlib.util.spec_from_file_location("etp", os.path.join(WEB, "scripts", "export_task_proportions.py"))
        m = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(m)
        self.assertEqual(m.build(), served, "re-run web/scripts/export_task_proportions.py")
        with open(os.path.join(ROOT, "docs", "phase2-report.md"), encoding="utf-8") as fh:
            rep = fh.read()
        sect = rep[rep.index("### 3.2"):rep.index("## 4.")]
        rows = dict((t, (int(p), int(n))) for t, p, n in re.findall(r"^\| (\d) \w+ \| (\d+) / \d+ / (\d+) \|", sect, re.M))
        self.assertEqual(len(rows), 8)
        for t, v in served["tasks"].items():
            self.assertEqual((v["with_error"], v["n"]), rows[t], f"task {t}")
        top = max(p / n for p, n in rows.values())
        self.assertEqual(served["highest_task"], [t for t, (p, n) in rows.items() if p / n == top])
        self.assertIn("Development data", served["label"])


class Markup(unittest.TestCase):
    def test_pages(self):
        for name in PAGES:
            p = Page()
            p.feed(open(os.path.join(PUB, name), encoding="utf-8").read())
            self.assertEqual(p.lang, "en", name)
            self.assertTrue(p.title, name)
            self.assertEqual(p.h1, 1, f"{name} should have exactly one h1")
            self.assertEqual(p.imgs_no_alt, [], name)
            dup = {i for i in p.ids if p.ids.count(i) > 1}
            self.assertEqual(dup, set(), f"duplicate ids in {name}")
            self.assertIn("main", p.ids, name)
            for link in p.links:
                if re.match(r"^(https?:|mailto:|#)", link):
                    continue
                target = link.split("#")[0].split("?")[0]
                self.assertTrue(os.path.exists(os.path.join(PUB, target)), f"{name}: broken link {link}")

    def test_figures_come_from_data(self):
        """Result-style numbers in page text must sit in a [data-fig] slot filled from evidence.json."""
        keys = set(re.findall(r'^\s+"([a-z0-9_.]+)": \(e\)', open(os.path.join(PUB, "assets", "figures.js"), encoding="utf-8").read(), re.M))
        result_like = re.compile(r"\d+\.\d+\s*%|\b0\.\d{2,}\b|\[\s*[−-]?\d+(\.\d+)?%?,|\bUSD \d|\b\d+ of \d+\b")
        for name in PAGES:
            src = open(os.path.join(PUB, name), encoding="utf-8").read()
            used = set(re.findall(r'data-fig="([^"]+)"', src))
            self.assertEqual(used - keys, set(), f"{name}: unknown figure keys")
            # Slots are pre-filled at build time by web/scripts/bake_figures.mjs (checked against the data in
            # figures.test.mjs); their content is set aside here so that only text typed outside a slot is examined.
            src = re.sub(r'(<[a-z0-9]+\b[^>]*\sdata-fig="[^"]+"[^>]*>)[^<]*', r"\1", src)
            body = re.sub(r"<(script|style|svg)\b.*?</\1>", "", src, flags=re.S)
            body = re.sub(r"<[^>]+>", " ", body)
            self.assertIsNone(result_like.search(body), f"{name}: hard-coded figure {result_like.search(body) and result_like.search(body).group(0)!r}")

    def test_repository_links_use_one_constant_and_public_files(self):
        """Repository links carry data-repo and are written from web/scripts/links.mjs; every file is in the release allowlist."""
        with open(os.path.join(ROOT, "closeout", "release_allowlist.tsv"), encoding="utf-8") as fh:
            allowed = {line.split("\t")[0] for line in fh.read().splitlines()[1:] if line}
        with open(os.path.join(WEB, "scripts", "links.mjs"), encoding="utf-8") as fh:
            repo = re.search(r'export const REPO = "([^"]+)"', fh.read()).group(1)
        for name in PAGES:
            with open(os.path.join(PUB, name), encoding="utf-8") as fh:
                src = fh.read()
            self.assertNotIn("redesign-linea", src, name)
            for tag in re.findall(r"<a\b[^>]*>", src):
                href = re.search(r'\shref="([^"]*)"', tag)
                if href and href.group(1).startswith(repo):
                    self.assertIn("data-repo=", tag, f"{name}: repository link not written from links.mjs: {tag}")
            for path in re.findall(r'data-repo="([^"]*)"', src):
                if path:
                    self.assertIn(path, allowed, f"{name}: {path} is not in the public-release candidate")

    def test_no_embedded_media_and_replay_defaults_to_4x(self):
        # No player from a video platform anywhere. The one exception (owner request, 2026-12-06) is the film on the
        # homepage: a single self-hosted file that is not requested until the visitor presses Play.
        for name in PAGES:
            with open(os.path.join(PUB, name), encoding="utf-8") as fh:
                src = fh.read()
            self.assertNotRegex(src, r"<(iframe|embed|object)\b", name)
            videos = re.findall(r"<video\b[^>]*>", src)
            if name != "index.html":
                self.assertEqual(videos, [], name)
                continue
            self.assertEqual(len(videos), 1, "the homepage holds exactly one film")
            self.assertIn('preload="none"', videos[0])
            self.assertNotRegex(videos[0], r"\bautoplay\b")
            block = re.search(r"<video\b[\s\S]*?</video>", src).group(0)
            for ref in re.findall(r'(?:src|poster|href)="([^"]+)"', block):
                self.assertNotRegex(ref, r"^(https?:)?//", f"film file must be self-hosted: {ref}")
                self.assertTrue(os.path.exists(os.path.join(PUB, ref)), f"missing film file {ref}")
            self.assertIn('kind="captions"', block)
            self.assertLess(os.path.getsize(os.path.join(PUB, "video", "unspoken-film.mp4")), 50 * 1024 * 1024)
            self.assertIn("AI-generated dramatization, not study participants", src)
        with open(os.path.join(PUB, "replay.html"), encoding="utf-8") as fh:
            self.assertRegex(fh.read(), r'aria-checked="true" data-speed="4"')

    def test_required_statements(self):
        cr = open(os.path.join(PUB, "prioritize.html"), encoding="utf-8").read()
        self.assertIn("Lower review priority does not mean the activity was error-free or that the person was safe.", cr)
        self.assertIn("Based on the held-out study results, not a test of caregiver behaviour.", cr)
        home = open(os.path.join(PUB, "index.html"), encoding="utf-8").read()
        for phrase in ("Hear what they", "Help, even when you cannot ask.",
                       "AI should make uncertainty visible, not hide it.", "Know the limits"):
            self.assertIn(phrase, home)
        for name in ("index.html", "prioritize.html", "explain.html"):
            text = open(os.path.join(PUB, name), encoding="utf-8").read()
            self.assertIn("not a real person's day", text.lower(), f"{name}: laboratory demonstration must be labelled")
        notice = open(os.path.join(PUB, "notice.html"), encoding="utf-8").read()
        self.assertIn("It does not establish an error, an emergency, a diagnosis or a need for help.", notice)
        for name in PAGES:
            text = open(os.path.join(PUB, name), encoding="utf-8").read()
            self.assertIn("CC BY 4.0", text, name)
            self.assertNotRegex(text, r"(?i)clinically validated (system|tool)(?! )|detects falls\b(?!.*not)", name)


if __name__ == "__main__":
    unittest.main()
