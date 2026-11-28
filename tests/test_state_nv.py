"""Builds a tiny Nevada chapter page and checks sections, history removal, skipped numbers and citations."""
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from lawcorpus import fmt  # noqa: E402
from lawcorpus.states import nv  # noqa: E402

PAGE = ("<html><head><title>NRS: CHAPTER 118A - LANDLORD AND TENANT: DWELLINGS</title></head><body lang=EN-US>"
        '<p class="Chapter"><a name=NRS118A></a>CHAPTER 118A - LANDLORD AND TENANT: DWELLINGS</p>'
        '<p class="COHead2">OBLIGATIONS OF LANDLORD</p>'
        '<p class="COLeadline"><a href="#NRS118ASec242">NRS&#8194;118A.242</a>        Security deposit: Limitation on amount.</p>'
        '<p class="J-Dash">_________</p>'
        '<p class="DocHeading">OBLIGATIONS OF LANDLORD</p>'
        '<p class="SectBody"><span class="Empty">      <a name=NRS118ASec242></a>NRS&#8194;</span><span\nclass="Section">118A.242</span>'
        '<span class="Empty">&#8194;&#8194;</span><span\nclass="Leadline">Security deposit: Limitation on amount\nor value.</span></p>'
        '<p class="SectBody">      1.&#8194;&#8194;The landlord may not demand or receive\na security deposit whose total amount exceeds 3 months\u2019 periodic rent; or</p>'
        "<p class=\"SectBody\"><span style='font-family:\"Wingdings 3\"'>\xca</span> any other sum.</p>"
        '<p class="SourceNote">      (Added to NRS by <a href="../Statutes/59th/Stats197706.html">1977, 1331</a>)</p>'
        '<p class="SectBody"><span class="Empty">      <a name=NRS118ASec243></a>NRS&#8194;</span><span class="Section">118A.243</span>'
        '<span class="Empty">&#8194;&#8194;</span><span class="Leadline">Repealed.</span><span class="Empty">&#8194;&#8194;</span>(See chapter 1, Statutes of Nevada 2019, at page 2.)</p>'
        "</body></html>")


class Nevada(unittest.TestCase):
    def test_chapter(self):
        tmp = Path(tempfile.mkdtemp())
        (tmp / "src").mkdir()
        (tmp / "src" / "NRS-118A.html").write_bytes(PAGE.encode("cp1252"))
        manifest = nv.build(tmp / "src", tmp / "out")
        self.assertEqual(manifest["sections"], 1)
        text = (tmp / "out" / "ch-118A.md").read_text()
        self.assertIn("# Nevada Revised Statutes Chapter 118A (Landlord and Tenant: Dwellings)", text)
        self.assertIn("**Obligations of Landlord**", text)
        self.assertIn("## § 118A.242 — Security deposit: Limitation on amount or value", text)
        block = fmt.section_block(text, "118A.242")
        self.assertIn("1. The landlord may not demand or receive a security deposit whose total amount exceeds 3 months’ periodic rent; or", block)
        self.assertIn("\nany other sum.", block)
        self.assertNotIn("Added to NRS", text)
        self.assertNotIn("118A.243", text)
        self.assertEqual(text.count("## § "), 1)
        citations = json.loads((tmp / "out" / "citations.json").read_text())
        self.assertEqual(citations["ch-118A.md#118A.242"]["cite"], "Nev. Rev. Stat. § 118A.242")
        self.assertEqual(citations["ch-118A.md#118A.242"]["url"], "https://www.leg.state.nv.us/NRS/NRS-118A.html#NRS118ASec242")


if __name__ == "__main__":
    unittest.main()
