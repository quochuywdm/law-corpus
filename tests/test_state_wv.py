"""Builds a tiny West Virginia article in the code site's page format and checks sections, skips and citations."""
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from lawcorpus import fmt  # noqa: E402
from lawcorpus.states import wv  # noqa: E402

ARTICLE = (
    "<div id='results-box'><div class='art-prev-next-box'><div class='art-prev'><a href='/37-6/'>Article 6</a></div>"
    "<span class='art-mid' data-crnt='25806'><a href='/37/'>All Articles</a></span><div class='art-next'><a href='/37-7/'>Article 7</a></div></div>"
    "<div id='ah-6A' class='art-head'><a href='/37-6A/'>ARTICLE 6A. RESIDENTIAL RENTAL SECURITY DEPOSITS.</a></div>"
    "<div class='sec-head' data-id='ah-6A'><a href='/37-6A-2/'>§37-6A-2. Security deposits.</a></div>"
    "<div class='sec-head' data-id='ah-6A'><a href='/37-6A-7/'>§37-6A-7. Repealed.</a></div>"
    "<div class='code-icon-box'><a href='/email/37-6A/'>email</a></div></div>"
)


def section_page(head, paragraphs):
    return (
        "<div id='results-box'><div id='ah-6A' class='art-head'>ARTICLE 6A. RESIDENTIAL RENTAL SECURITY DEPOSITS.</div><div class='sec-head' data-id='ah-6A'>\n"
        f"<div class='sectiontext hid'><h4>{head}</h4>\n\t\t" + "".join(f"<p>{p}</p>" for p in paragraphs) + "</div></div>"
        "<div><div class='secdiv next' data-c='37' data-a='6A' data-s='3'><a href='/37-6A-3/'><span>Next</span>§37-6A-3. Records.</a></div></div>"
    )


class WestVirginia(unittest.TestCase):
    def test_article(self):
        tmp = Path(tempfile.mkdtemp())
        src = tmp / "src"
        (src / "articles").mkdir(parents=True)
        (src / "sections").mkdir()
        (src / "chapters.tsv").write_text("37\tCHAPTER 37. REAL PROPERTY.\n")
        (src / "articles" / "37-6A.html").write_text(ARTICLE)
        (src / "sections" / "37-6A-2.html").write_text(section_page("§37-6A-2. Security deposits.", [
            "(a) Upon termination of the tenancy, any security deposit held by the landlord shall be delivered to the tenant.",
            "(b) The landlord&#39;s successor is bound by this section."]))
        (src / "sections" / "37-6A-7.html").write_text(section_page("§37-6A-7. Repealed.", ["Acts, 2010 Reg. Sess., Ch. 24."]))
        manifest = wv.build(src, tmp / "out")
        self.assertEqual(manifest["sections"], 1)
        text = (tmp / "out" / "ch-37.md").read_text()
        self.assertIn("# West Virginia Code chapter 37. Real Property", text)
        self.assertIn("**ARTICLE 6A. RESIDENTIAL RENTAL SECURITY DEPOSITS**", text)
        block = fmt.section_block(text, "37-6A-2")
        self.assertIn("any security deposit held by the landlord", block)
        self.assertIn("The landlord's successor", block)
        self.assertNotIn("37-6A-3", text)
        cite = json.loads((tmp / "out" / "citations.json").read_text())["ch-37.md#37-6A-2"]
        self.assertEqual(cite["cite"], "W. Va. Code § 37-6A-2")
        self.assertEqual(cite["url"], "https://code.wvlegislature.gov/37-6A-2/")

    def test_links(self):
        self.assertEqual(wv.article_links(ARTICLE, "37"), ["37-6", "37-7", "37-6A"])
        self.assertEqual(wv.section_links(ARTICLE, "37-6A"), ["37-6A-2", "37-6A-7"])


if __name__ == "__main__":
    unittest.main()
