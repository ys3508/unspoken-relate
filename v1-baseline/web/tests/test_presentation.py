"""Responsive presentation rule: scientific qualifiers are never truncated or hidden, at any screen width.

Scans public/assets/site.css, including inside @media blocks, for rules on the shared evidence format and the Notice
evidence lines, and fails on any property that could cut off or hide their text. A synthetic presentation check,
not clinical or human-subject validation. Run: .venv/bin/python -m unittest web/tests/test_presentation.py
"""
import os
import re
import unittest

CSS = os.path.join(os.path.dirname(__file__), "..", "public", "assets", "site.css")
GUARDED = re.compile(r"\.(evf|evg|evi|nep__ev|nep__bnote|nep__line|ndisc|nsynth|nnotes|notice|xp__method)\b")
FORBIDDEN = [
    (re.compile(r"text-overflow\s*:"), "text-overflow"),
    (re.compile(r"line-clamp\s*:"), "line clamping"),
    (re.compile(r"max-height\s*:"), "max-height"),
    (re.compile(r"overflow(-y|-x)?\s*:\s*(hidden|clip)"), "hidden overflow"),
    (re.compile(r"display\s*:\s*none"), "display: none"),
    (re.compile(r"visibility\s*:\s*hidden"), "visibility: hidden"),
    (re.compile(r"white-space\s*:\s*nowrap"), "nowrap"),
    (re.compile(r"(^|;|\{)\s*height\s*:\s*\d"), "fixed height"),
]


def rules(css):
    css = re.sub(r"/\*.*?\*/", "", css, flags=re.S)
    for m in re.finditer(r"([^{}]+)\{([^{}]*)\}", css):
        yield m.group(1).strip(), m.group(2)


class QualifiersNeverHidden(unittest.TestCase):
    def test_no_truncating_or_hiding_properties(self):
        with open(CSS, encoding="utf-8") as f:
            css = f.read()
        checked = 0
        for selector, body in rules(css):
            if not GUARDED.search(selector):
                continue
            checked += 1
            for pat, name in FORBIDDEN:
                self.assertIsNone(pat.search(body), f"{name} on {selector}")
        self.assertGreater(checked, 15, "guarded rules were found")

    def test_long_words_wrap(self):
        with open(CSS, encoding="utf-8") as f:
            css = f.read()
        for sel in (".evi {", ".nep__ev li {"):
            body = css[css.index(sel):css.index("}", css.index(sel))]
            self.assertIn("overflow-wrap: anywhere", body, sel)


if __name__ == "__main__":
    unittest.main()
