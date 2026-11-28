"""Builds a tiny Montana part from saved index and section pages and checks catchlines, history removal and citations."""
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from lawcorpus import fmt  # noqa: E402
from lawcorpus.states import mt  # noqa: E402

INDEX = ('<div class="mca-content mca-toc"><div class="section-index-header">'
         '<h3 class="section-title-title">\n TITLE 70. PROPERTY\n</h3><h2 class="section-chapter-title">\n CHAPTER 25. RESIDENTIAL TENANTS\' SECURITY DEPOSITS\n</h2>'
         '<h1 class="section-part-title">\n Part 2. Rights and Duties\n</h1></div><div class="section-toc-content"><ul>'
         '<li class="line"><a href="./section_0010/0700-0250-0020-0010.html"><span class="citation">70-25-201</span>&nbsp;Security deposit -- deductions authorized therefrom</a></li>'
         '<li class="line"><a href="./section_0020/0700-0250-0020-0020.html"><span class="citation">70-25-202</span>&nbsp;Repealed</a></li>'
         '<li class="line"><a href="./section_0030/0700-0250-0020-0030.html"><span class="citation">70-25-203</span>&nbsp;through 70-25-209 reserved</a></li>'
         '</ul></div></div>')
SECTION = ('<div class="mca-content mca-toc"><div class="section-header"><h1 class="section-section-title">Security Deposit</h1></div>'
           '<div class="section-doc" id="mca_0700-0250-0020-0010"><div class="section-content">'
           '<p class="line-indent"><span class="catchline"><span class="citation">70-25-201</span>.&#8195;Security deposit -- deductions authorized therefrom.</span> (1) A landlord may deduct from the security deposit\n a sum equal to the damage.</p>'
           '<p class="line-indent">(2)\tAt the request of either party, the premises may be inspected.</p></div></div>'
           '<div class="history-doc" id="mca_0700-0250-0020-0010_hist"><div class="history-content"><p class="line-indent">'
           '<span class="header">History:</span>&#8195;En. 42-303 by Sec. 3, Ch. 219, L. 1974.</p></div></div></div>')
REPEALED = ('<div class="mca-content mca-toc"><div class="section-doc" id="mca_0700-0250-0020-0020"><div class="section-content"><p class="line-indent">'
            '<span class="skip-running-header"></span><span class="catchline"><span class="citation">70-25-202</span>.&#8195;Repealed.</span> Sec. 1, Ch. 1, L. 2001.</p></div></div></div>')


class Montana(unittest.TestCase):
    def test_part(self):
        tmp = Path(tempfile.mkdtemp())
        src, out = tmp / "src", tmp / "out"
        part = src / "title_0700/chapter_0250/part_0020"
        (part / "section_0010").mkdir(parents=True)
        (part / "section_0020").mkdir()
        (part / "sections_index.html").write_text(INDEX, encoding="utf-8")
        (part / "section_0010/0700-0250-0020-0010.html").write_text(SECTION, encoding="utf-8")
        (part / "section_0020/0700-0250-0020-0020.html").write_text(REPEALED, encoding="utf-8")
        manifest = mt.build(src, out)
        self.assertEqual(manifest["sections"], 1)
        text = (out / "title-70/ch-25.md").read_text()
        self.assertIn("# Montana Code Annotated Title 70 (Property), Chapter 25. Residential Tenants' Security Deposits", text)
        self.assertIn("**Part 2. Rights and Duties**", text)
        self.assertIn("## § 70-25-201 — Security deposit -- deductions authorized therefrom", text)
        block = fmt.section_block(text, "70-25-201")
        self.assertIn("(1) A landlord may deduct from the security deposit a sum equal to the damage.", block)
        self.assertIn("(2) At the request of either party", block)
        self.assertNotIn("History", block)
        self.assertNotIn("1974", block)
        citations = json.loads((out / "citations.json").read_text())
        self.assertEqual(citations["title-70/ch-25.md#70-25-201"]["cite"], "Mont. Code Ann. § 70-25-201")
        self.assertEqual(citations["title-70/ch-25.md#70-25-201"]["url"], "https://mca.legmt.gov/bills/mca/title_0700/chapter_0250/part_0020/section_0010/0700-0250-0020-0010.html")

    def test_index_lines_without_law_are_not_fetched(self):
        names = [mt.text(name) for _, _, name in mt.SECTION_LINE.findall(INDEX)]
        self.assertEqual([bool(mt.GONE.match(name)) for name in names], [False, True, True])


if __name__ == "__main__":
    unittest.main()
