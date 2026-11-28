"""Builds a tiny South Carolina chapter page and checks sections, history and notes removal, skipped numbers and citations."""
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from lawcorpus import fmt  # noqa: E402
from lawcorpus.states import sc  # noqa: E402

PAGE = ('<html><body><div class="mainwidepanel"><h2 class="barheader">South Carolina Code of Laws<br />Unannotated<br /></h2>'
        '<div id="contentsection">\n<div style="font-weight: bold; text-align: center;">Title 27 - PROPERTY AND CONVEYANCES</div>\n<br />\n'
        '<div style="text-align: center;">CHAPTER 40</div>\n<div style="text-align: center;">Residential Landlord and Tenant Act</div><br />\n'
        '<div style="text-align: center;">ARTICLE 3</div>\n<div style="text-align: center;">Landlord Obligations</div><br />\n'
        '<span style="font-weight: bold;"> SECTION 27-40-410.</span> Security deposits; prepaid rent.<br /><br />\n'
        "\t(a) Upon termination of the tenancy, property or money held by the landlord as security must be returned.<br /><br />\n"
        "\t(b) Section 27-40-510 sets the tenant&#39;s duties.<br /><br />\n"
        "HISTORY: 1986 Act No. 336, SECTION 1; 2026 Act No. 184 (H.3569), SECTION 2, eff May 18, 2026.<br /><br />\n"
        "Effect of Amendment<br /><br />\n\t2026 Act No. 184, SECTION 2, added a definition.<br /><br />\n"
        '<span style="font-weight: bold;"> SECTION 27-40-420.</span> Repealed by 2000 Act No. 1, SECTION 2, eff July 1, 2000.<br /><br />\n'
        '<span style="font-weight: bold;"> SECTION 27-40-430.</span> Disclosure.<br /><br />\n'
        "\tThe landlord shall disclose the name of the manager.<br /><br />\nHISTORY: 1986 Act No. 336, SECTION 1.<br /><br />\n"
        "Code Commissioner&#39;s Note<br /><br />\n\tAt the direction of the Code Commissioner, a reference was changed.<br /><br />\n"
        '\n</div>\n</div><div id="footer">South Carolina Legislative Services Agency</div></body></html>')


class SouthCarolina(unittest.TestCase):
    def test_chapter(self):
        tmp = Path(tempfile.mkdtemp())
        (tmp / "src").mkdir()
        (tmp / "src" / "t27c040.html").write_bytes(PAGE.encode("cp1252"))
        manifest = sc.build(tmp / "src", tmp / "out")
        self.assertEqual(manifest["sections"], 2)
        text = (tmp / "out" / "title27" / "ch-40.md").read_text()
        self.assertIn("# South Carolina Code Title 27, Chapter 40 (Residential Landlord and Tenant Act)", text)
        self.assertIn("**Article 3. Landlord Obligations**", text)
        block = fmt.section_block(text, "27-40-410")
        self.assertIn("as security must be returned.", block)
        self.assertIn("(b) Section 27-40-510 sets the tenant's duties.", block)
        for note in ("HISTORY", "Effect of Amendment", "added a definition", "Code Commissioner"):
            self.assertNotIn(note, text)
        self.assertNotIn("27-40-420", text)
        self.assertIn("disclose the name of the manager.", fmt.section_block(text, "27-40-430"))
        citations = json.loads((tmp / "out" / "citations.json").read_text())
        self.assertEqual(citations["title27/ch-40.md#27-40-410"]["cite"], "S.C. Code Ann. § 27-40-410")
        self.assertEqual(citations["title27/ch-40.md#27-40-410"]["url"], "https://www.scstatehouse.gov/code/t27c040.php")


if __name__ == "__main__":
    unittest.main()
