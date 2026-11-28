"""Builds a tiny Alaska chapter print page in the source format and checks sections, repealed numbers and citations."""
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from lawcorpus import fmt  # noqa: E402
from lawcorpus.states import ak  # noqa: E402

TOC = b'<a onclick=loadTOC("34"); href=javascript:void(0) >Title 34. Property. <BR> </a><li><a onclick=loadTOC("34.03"); href=javascript:void(0) ><b>Chapter 03. Uniform Residential Landlord and Tenant Act.<BR></h6> </a></li>'
PAGE = ('<p><p><div class="statute"><b><a name="34.03"> </a><h6>Chapter 03. Uniform Residential Landlord and Tenant Act.<BR></h6></b>'
        '<b><h7>Article 3. Landlord Obligations.</h7><BR></b>'
        '<b><a name="34.03.070"> </a>Sec. 34.03.070.   Security deposits and prepaid rent. <BR></b>'
        '&nbsp;(a) A landlord may not demand a security deposit in excess of two months\x92 periodic rent.<BR><BR>'
        '&nbsp;(b) In this subsection, damages<BR>&nbsp;&nbsp;&nbsp;&nbsp;(1) means deterioration of the premises;<BR><BR><BR><BR>'
        '<b><a name="34.03.075"> </a>Sec. 34.03.075.   Old rule. [Repealed, \xa7 4 ch 1 SLA 1990.] <BR></b><BR><BR></p>'
        '<b><a name="34.03.080"> </a>Sec. 34.03.080.   Disclosure. <BR></b>A landlord shall disclose the <b>name</b> of the manager.<BR><BR></p></div>')


class Alaska(unittest.TestCase):
    def test_chapter(self):
        tmp = Path(tempfile.mkdtemp())
        src, out = tmp / "src", tmp / "out"
        src.mkdir()
        (src / "toc-34.html").write_bytes(TOC)
        (src / "print-34.03.html").write_bytes(PAGE.encode("latin-1"))
        manifest = ak.build(src, out)
        self.assertEqual(manifest["sections"], 2)
        text = (out / "ch-34.03.md").read_text()
        self.assertIn("# Alaska Statutes Chapter 34.03. Uniform Residential Landlord and Tenant Act (Title 34. Property)", text)
        self.assertIn("**Article 3. Landlord Obligations**", text)
        block = fmt.section_block(text, "34.03.070")
        self.assertIn("## § 34.03.070 — Security deposits and prepaid rent", block)
        self.assertIn("in excess of two months’ periodic rent.", block)
        self.assertIn("\n(1) means deterioration of the premises;", block)
        self.assertNotIn("34.03.075", text)
        self.assertIn("disclose the name of the manager.", fmt.section_block(text, "34.03.080"))
        citation = json.loads((out / "citations.json").read_text())["ch-34.03.md#34.03.070"]
        self.assertEqual(citation["cite"], "Alaska Stat. § 34.03.070")
        self.assertEqual(citation["url"], "https://www.akleg.gov/basis/statutes.asp#34.03.070")


if __name__ == "__main__":
    unittest.main()
