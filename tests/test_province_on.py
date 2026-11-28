"""Builds a tiny Ontario e-Laws statute and checks sections, headings, history removal, left-out text and citations."""
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from lawcorpus import fmt  # noqa: E402
from lawcorpus.provinces import on  # noqa: E402

CONTENT = (
    '<div class="WordSection1">\r \n<p class="MsoNormal"></p>\r \n<p class="toc tocExpandable">CONTENTS</p>\r \n'
    '<div align="center">\r \n<table class="MsoNormalTable" border="0" cellspacing="0" cellpadding="0" >  <tbody><tr>   <td  >   '
    '<p class="TOCid"><a href="#BK1" title="Section 105."><u><span>105.</span></u></a></p>   </td>   <td  >   <p class="table">Security deposits, limitation</p>   </td>  </tr> </tbody></table>\r \n</div>\r \n'
    '<p class="partnum"><a name="BK167"></a>part vii <br>  rules relating to rent</p>\r \n'
    '<p class="heading1"><a name="BK168"></a>General Rules</p>\r \n'
    '<p class="headnote">Rent deposit may be required</p>\r \n'
    '<p class="section"><a name="BK170"></a><b>106 </b>(1) A landlord may require a tenant to pay a rent deposit with respect to a tenancy if the landlord does so on or before entering into the tenancy agreement.  <span class="citation">2006, c. 17, s. 106 (1).</p></span>\r \n'
    '<p class="headnote">Amount of rent deposit</p>\r \n'
    '<p class="subsection">(2) The amount of a rent deposit shall not be more than the lesser of the amount of rent for one rent period and the amount of rent for one month.  <span class="citation">2006, c. 17, s. 106 (2)</span>; <span class="citation">2013, c. 3, s. 32 (1).</p></span>\r \n'
    '<p class="subsection">(3) <span class="ovsmallcap">Repealed</span>: <span class="citation">2017, c. 13, s. 3 (2).</p></span>\r \n'
    '<p class="subsection">(8) Despite subsection (6), the first interest payment shall be adjusted so that,</p>\r \n'
    '<p class="paragraph">  (a)  the interest payable in respect of the period ending before the day this subsection comes into force is based on the annual rate of 6 per cent; and</p>\r \n'
    '<p class="Pnote">Note: On a day to be named by proclamation of the Lieutenant Governor, subsection 106 (8) of the Act is repealed. (See: <span class="citation">2023, c. 10, Sched. 7, s. 2)</p></span>\r \n'
    '<p class="Yheadnote">Notice requirements</p>\r \n<p class="Ysubsection">(9) A notice not yet in force.</p>\r \n'
    '<p class="footnoteLeft  amendments-heading  collapsed"><b>Section Amendments with date in force (d/m/y)</b></p>\r \n'
    '<p class="footnoteLeft amendments collapsed"><a href="/laws/statute/S13003#s32"><span class="citation">2013, c. 3, s. 32</a> - 01/06/2014</p></span>\r \n'
    '<p class="headnote">Assignment of numbers</p>\r \n'
    '<p class="subsection"><a name="BK171"></a><b>107 </b>(1) The Minister may assign a number to a child.  2014, c.\xa011, Sched.\xa01, s.\xa0107\xa0(1).</p>\r \n'
    '<p class="section"><b>108 </b><span class="ovsmallcap">Omitted (enacts short title of this Act)</span>.  <span class="citation">2006, c. 17, s. 108.</p></span>\r \n'
    '<p class="schedule"><a name="BK200"></a>Schedule 1</p>\r \n<p class="section">1 Schedule text is left out.</p>\r \n</div>'
)


class Ontario(unittest.TestCase):
    def test_statute(self):
        tmp = Path(tempfile.mkdtemp())
        (tmp / "src" / "statute").mkdir(parents=True)
        (tmp / "src" / "index.json").write_text(json.dumps([{"alias": "statute/06r17", "title": "Residential Tenancies Act, 2006, S.O. 2006, c. 17", "act": "Residential Tenancies Act, 2006"}]))
        doc = {"content": CONTENT, "title": "Residential Tenancies Act, 2006, S.O. 2006, c. 17", "actName": {"en": "Residential Tenancies Act, 2006"}, "comments": {"consolidationPeriod": "September 21, 2026"}}
        (tmp / "src" / "statute" / "06r17.json").write_text(json.dumps(doc))
        manifest = on.build(tmp / "src", tmp / "out")
        self.assertEqual(manifest["sections"], 2)
        text = (tmp / "out" / "statutes" / "06r17.md").read_text()
        self.assertIn('copyright: "© King\'s Printer for Ontario, 2006"', text)
        self.assertIn("**Part VII — Rules Relating to Rent**", text)
        self.assertIn("**General Rules**", text)
        self.assertIn("## § 106 — Rent deposit may be required", text)
        block = fmt.section_block(text, "106")
        self.assertIn("- (1) A landlord may require a tenant to pay a rent deposit", block)
        self.assertIn("- (2) The amount of a rent deposit shall not be more than the lesser of the amount of rent for one rent period and the amount of rent for one month.\n", block)
        self.assertIn("  - (a) the interest payable", block)
        for gone in ("2006, c. 17", "2013, c. 3", "Repealed", "Note:", "not yet in force", "Amount of rent deposit", "Section Amendments"):
            self.assertNotIn(gone, block)
        numbers = fmt.section_block(text, "107")
        self.assertIn("## § 107 — Assignment of numbers", numbers)
        self.assertIn("- (1) The Minister may assign a number to a child.", numbers)
        self.assertNotIn("Sched.", numbers)
        self.assertNotIn("§ 108", text)
        self.assertNotIn("Schedule text", text)
        self.assertNotIn("CONTENTS", text)
        citations = json.loads((tmp / "out" / "citations.json").read_text())
        self.assertEqual(citations["statutes/06r17.md#106"]["cite"], "Residential Tenancies Act, 2006, S.O. 2006, c. 17, s. 106")
        self.assertEqual(citations["statutes/06r17.md#106"]["url"], "https://www.ontario.ca/laws/statute/06r17#BK170")
        self.assertEqual(fmt.check(tmp / "out", on.SAMPLES[:1], 1), [])

    def test_statute_list(self):
        answer = {"aggregations": {"act": {"buckets": [{"statute": {"statute_hits": {"hits": {"hits": [{"_source": {
            "act": {"en": "Absconding Debtors Act"}, "alias": {"en": "statute/90a02"}, "state": {"en": "current"}, "title": {"en": "Absconding Debtors Act, R.S.O. 1990, c. A.2 "}}}]}}}}]}}}
        self.assertEqual(on.statute_list(answer), [{"alias": "statute/90a02", "title": "Absconding Debtors Act, R.S.O. 1990, c. A.2", "act": "Absconding Debtors Act"}])


if __name__ == "__main__":
    unittest.main()
