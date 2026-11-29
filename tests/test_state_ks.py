"""Builds a tiny Kansas chapter from kslegislature.gov section pages and checks headings, fractions, history left out and citations."""
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from lawcorpus.states import ks  # noqa: E402

PATH = "058_000_0000_chapter/058_025_0000_article/058_025_0050_section/058_025_0050_k"
PAGE = ('<html><body><a href="https://www.kslegislature.gov/cdn-cgi/content?id=x">trap</a><div class="statute-body">'
        '<table><tr><td><a href="../">Prev</a></td></tr></table><table><td><p class="P1"><span class="stat_5f_number">58-2550.</span> '
        '<span class="stat_5f_caption">Security deposits; amounts.</span> (a) A landlord may not demand a deposit above 1<span class="T1">1</span>/<span class="T2">2</span> months\' rent.</p>'
        '<p class="p_pt">(b) The landlord shall return the balance.</p></td></table>'
        '<table><td><p class="p_pt"><span class="t_bold">History:</span> L. 1975, ch. 290, § 11.</p></td></table>'
        '</div><aside class="statute-sidebar"></aside><p class="statute-year">&#169; 2026 Revisor of Statutes</p></body></html>')
REPEALED = ('<div class="statute-body"><p class="p_pt"><span class="stat_5f_number">58-2599.</span> <span class="stat_5f_caption">Repealed.</span></p>'
            '<p class="p_pt"><span class="t_bold">History:</span> L. 1990.</p></div><aside class="statute-sidebar">')


class Kansas(unittest.TestCase):
    def test_chapter(self):
        tmp = Path(tempfile.mkdtemp())
        src, out = tmp / "src", tmp / "out"
        gone = PATH.replace("0050", "0099")
        plan = {"chapters": [{"dir": "058_000_0000_chapter", "name": "Chapter 58. - PERSONAL AND REAL PROPERTY",
                              "articles": [{"dir": "058_025_0000_article", "name": "Article 25. - LANDLORDS AND TENANTS", "sections": [PATH, gone]}]}],
                "sections": [PATH, gone]}
        src.mkdir()
        (src / "plan.json").write_text(json.dumps(plan))
        for path, html in ((PATH, PAGE), (gone, REPEALED)):
            file = src / "sections" / f"{path}.html"
            file.parent.mkdir(parents=True, exist_ok=True)
            file.write_text(html)
        manifest = ks.build(src, out)
        self.assertEqual(manifest["sections"], 1)
        text = (out / "ch-58.md").read_text()
        self.assertIn("# Kansas Statutes Chapter 58. Personal and Real Property", text)
        self.assertIn("**Article 25. Landlords and Tenants**", text)
        self.assertIn("## § 58-2550 — Security deposits; amounts\n\n(a) A landlord may not demand a deposit above 1 1/2 months' rent.\n(b) The landlord shall return the balance.", text)
        self.assertNotIn("History", text)
        self.assertNotIn("Revisor", text)
        citation = json.loads((out / "citations.json").read_text())["ch-58.md#58-2550"]
        self.assertEqual(citation, {"cite": "K.S.A. 58-2550", "url": f"https://www.kslegislature.gov/b2025_26/laws/{PATH}/"})

    def test_challenge_stops(self):
        original = ks.get
        ks.get = lambda url, delay=0: b"<html><title>Just a moment...</title></html>"
        try:
            with self.assertRaises(SystemExit):
                ks.page("https://www.kslegislature.gov/b2025_26/laws/")
        finally:
            ks.get = original


if __name__ == "__main__":
    unittest.main()
