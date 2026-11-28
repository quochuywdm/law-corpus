"""Builds a tiny Connecticut chapter page in the General Assembly's format and checks sections, notes, skips and citations."""
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from lawcorpus import fmt  # noqa: E402
from lawcorpus.states import ct  # noqa: E402

NAV = '<table class="nav_tbl">\n<tr>\n<td><a class="nav_link" href="#TOC">(Return to Chapter<br/>Table of Contents)</a></td>\n</tr>\n</table>\n'
PAGE = (
    '<html><body><div id="chap_831.htm" lang="en-US">\n<h2 class="chap-no">CHAPTER 831*</h2>\n<h2 class="chap-name">SECURITY DEPOSITS</h2>\n'
    '<p class="front-note-first">*See Sec. 8-206e re housing assistance.</p>\n<h4 class="chap_toc_hd" id="TOC">Table of Contents</h4>\n'
    '<br/><h4>\n<a href ="/2026/sup/titles.htm">Note: Readers should refer to the 2026 Supplement.</a>\n<h4/>\n'
    '<p class="toc_catchln"><a href="#sec_47a-21">Sec. 47a-21. Security deposits.</a></p>\n'
    '<p class="toc_catchln"><a href="#sec_47a-21a">Sec. 47a-21a.</a> <b>Transferred</b></p>\n'
    '<p class="toc_catchln"><a href="#secs_47a-21b_to_47a-21d">Secs. 47a-21b to 47a-21d.</a> <b>Reserved</b></p>\n'
    '<hr class="chaps_pg_bar"/>\n<h3 class="part-no">PART I*</h3>\n<h3 class="part-name">GENERAL PROVISIONS</h3>\n'
    '<p><span class="catchln" id="sec_47a-21">Sec. 47a-21. (Formerly Sec. 47-22a). Security deposits.</span> (a) As used in this section:</p>\n'
    '<p>(1) &#x201C;Landlord&#x201D; means any landlord of residential real property;</p>\n'
    '<table><tr><td>Year</td><td>Rate</td></tr></table>\n'
    '<p>(d) A landlord shall return the security deposit within twenty-one days.</p>\n'
    '<p class="source-first">(P.A. 79-571, S. 13; P.A. 24-143, S. 16.)</p>\n'
    '<p class="history-first">History: P.A. 79-571 added Subsec. (d).</p>\n'
    '<p class="annotation-first">Cited. 38 CS 1.</p>\n' + NAV
    + '<p><span class="catchln" id="sec_47a-21a">Sec. 47a-21a.</span> Transferred to Chapter 814c, Sec. <a href ="chap_814c.htm#sec_46a-64a">46a-64a</a>.</p>\n' + NAV
    + '<p><span class="catchln" id="sec_47a-21e">Sec. 47a-21e. Interest on deposits.</span> Section 47a-21e is repealed, effective October 1, 2003.</p>\n'
    + '<p class="source-first">(P.A. 03-1, S. 2.)</p>\n' + NAV
    + '<p><span class="catchln" id="secs_47a-21b_to_47a-21d">Secs. 47a-21b to 47a-21d.</span> Reserved for future use.</p>\n' + NAV
    + "</div>\n</body>\n</html>\n"
)


class Connecticut(unittest.TestCase):
    def test_chapter_page(self):
        tmp = Path(tempfile.mkdtemp())
        (tmp / "src").mkdir()
        (tmp / "src" / "chap_831.htm").write_text(PAGE, encoding="utf-8")
        manifest = ct.build(tmp / "src", tmp / "out")
        self.assertEqual(manifest["sections"], 1)
        text = (tmp / "out" / "title-47a/ch-831.md").read_text()
        self.assertIn("# Connecticut General Statutes Title 47a, Chapter 831. Security Deposits", text)
        self.assertIn("**PART I. GENERAL PROVISIONS**", text)
        self.assertIn("## § 47a-21 — Security deposits", text)
        block = fmt.section_block(text, "47a-21")
        self.assertIn("(a) As used in this section:", block)
        self.assertIn("Year | Rate", block)
        self.assertIn("within twenty-one days", block)
        self.assertNotIn("P.A. 79-571", block)
        self.assertNotIn("Cited.", block)
        self.assertNotIn("Readers should refer", text)
        self.assertNotIn("47a-21e", text)
        cite = json.loads((tmp / "out" / "citations.json").read_text())["title-47a/ch-831.md#47a-21"]
        self.assertEqual(cite["cite"], "Conn. Gen. Stat. § 47a-21")
        self.assertEqual(cite["url"], "https://www.cga.ct.gov/current/pub/chap_831.htm#sec_47a-21")

    def test_certificate_chain_loads(self):
        # The embedded PEM must parse, or every request would fail on GitHub.
        self.assertIsNotNone(ct.opener())


if __name__ == "__main__":
    unittest.main()
