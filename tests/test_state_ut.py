"""Builds a tiny Utah title file in the Legislature's XML format and checks sections, versions, history removal and citations."""
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from lawcorpus import fmt  # noqa: E402
from lawcorpus.states import ut  # noqa: E402

TITLE = ('<title number="57"><catchline>Real Estate</catchline><chapter number="57-17"><catchline>Residential Rental Deposits</catchline>'
         '<part number="57-17-1"><catchline>General Provisions</catchline>'
         '<section number="57-17-3"><enddate type="SC">1/1/2000</enddate><histories><history>Amended by Chapter <modchap sess="1999GS">1</modchap>, 1999 General Session</history>'
         '<modyear>1999</modyear></histories><catchline>Old version.</catchline>Old text.</section>'
         '<section number="57-17-3"><effdate>1/1/2000</effdate><histories><history>Amended by Chapter <modchap sess="2025GS">275</modchap>, 2025 General Session</history>'
         '<modyear>2025</modyear></histories><catchline>Deductions from deposit -- Time for return.</catchline>'
         '<subsection number="57-17-3(1)">The owner shall mail to the renter:<subsection number="57-17-3(1)(a)">\nthe balance of any deposit; and</subsection>'
         '<subsection number="57-17-3(1)(b)">a notice that refers to Section <xref depth="3" refnumber="57-17-1">57-17-1</xref>.</subsection></subsection>'
         '<subsection number="57-17-3(2)">The form:<eol/><tab/><center>TENANT\'S NOTICE</center></subsection></section>'
         '<section number="57-17-4"><effdate>1/1/2099</effdate><histories><history>Enacted by Chapter 9, 2098 General Session</history></histories>'
         '<catchline>Not yet in force.</catchline>Future text.</section>'
         '</part></chapter></title>')
INDEX = ('<a href="Title16/16.html?v=C16_1800010118000101">Title 16</a><a href="Title16/16.html?v=C16_2026050620261001">Title 16</a>'
         '<a href="Title57/57.html?v=C57_1800010118000101">Title 57</a><a href="Title99/99.html?v=C99_2099010120990101">Title 99</a>')


class Utah(unittest.TestCase):
    def test_title(self):
        tmp = Path(tempfile.mkdtemp())
        src, out = tmp / "src", tmp / "out"
        src.mkdir()
        (src / "title57.xml").write_text(TITLE)
        manifest = ut.build(src, out)
        self.assertEqual(manifest["sections"], 1)
        text = (out / "title57/ch-17.md").read_text()
        self.assertIn("# Utah Code Title 57 (Real Estate), Chapter 17: Residential Rental Deposits", text)
        self.assertIn("**Part 1: General Provisions**", text)
        block = fmt.section_block(text, "57-17-3")
        self.assertIn("## § 57-17-3 — Deductions from deposit -- Time for return", block)
        self.assertIn("(1) The owner shall mail to the renter:\n(a) the balance of any deposit; and\n(b) a notice that refers to Section 57-17-1.", block)
        self.assertIn("(2) The form:\nTENANT'S NOTICE", block)
        self.assertNotIn("Old text", text)
        self.assertNotIn("Future text", text)
        self.assertNotIn("General Session", text)
        citation = json.loads((out / "citations.json").read_text())["title57/ch-17.md#57-17-3"]
        self.assertEqual(citation["cite"], "Utah Code § 57-17-3")
        self.assertEqual(citation["url"], "https://le.utah.gov/xcode/Title57/Chapter17/57-17-S3.html")

    def test_title_versions(self):
        self.assertEqual(ut.current_titles(INDEX, "20261128"), {"16": "C16_2026050620261001", "57": "C57_1800010118000101"})
        self.assertEqual(ut.current_titles(INDEX, "20260901")["16"], "C16_1800010118000101")


if __name__ == "__main__":
    unittest.main()
