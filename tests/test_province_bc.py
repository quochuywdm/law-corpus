"""Builds tiny BC Laws Act XML files and checks sections, headings, left-out text, split Acts and citations."""
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from lawcorpus import fmt  # noqa: E402
from lawcorpus.provinces import bc  # noqa: E402

HEAD = ('<?xml version="1.0" encoding="UTF-8"?><!-- This information is licensed under the Queen\'s Printer License of British Columbia. -->'
        '<act:act xmlns:act="http://www.gov.bc.ca/2013/legislation/act" xmlns:bcl="http://www.gov.bc.ca/2013/bclegislation" xmlns:in="http://www.qp.gov.bc.ca/2013/inline" '
        'xmlns:oasis="http://docs.oasis-open.org/ns/oasis-exchange/table" xmlns:xlink="http://www.w3.org/1999/xlink" {attrs}>')

RTA = HEAD.format(attrs='id="00_02078_01"') + """
  <act:title>Residential Tenancy Act</act:title><act:chapter>78</act:chapter><act:yearenacted>2002</act:yearenacted>
  <act:content>
    <bcl:part id="d2e21"><bcl:num>1</bcl:num><?amendment-start citation="2026-12-1"?><bcl:text>Interpretation</bcl:text><?amendment-end?>
      <bcl:section id="d2e42"><bcl:marginalnote>Definitions</bcl:marginalnote><bcl:num>1</bcl:num><bcl:text>In this Act:</bcl:text>
        <bcl:definition id="d2e53"><bcl:text>
          <in:term>application for dispute resolution</in:term> means an application to the director under section 58 (1) <in:desc>[determining disputes]</in:desc>;</bcl:text></bcl:definition>
      </bcl:section>
    </bcl:part>
    <bcl:part id="d2e900"><bcl:num>2</bcl:num><bcl:text>Gone Part</bcl:text>
      <bcl:section id="d2e901"><bcl:marginalnote>Not in force</bcl:marginalnote><bcl:num>20</bcl:num><bcl:text>[Not in force.]</bcl:text></bcl:section>
    </bcl:part>
    <bcl:part id="d2e1000"><bcl:num>3</bcl:num><bcl:text>Rights and Obligations</bcl:text>
      <bcl:division id="d2e1001"><bcl:num>1</bcl:num><bcl:text>Deposits</bcl:text>
        <bcl:section id="d2e3102"><bcl:marginalnote>Return of security deposit and pet damage deposit</bcl:marginalnote><bcl:num>38</bcl:num>
          <bcl:subsection id="d2e3110"><bcl:num>1</bcl:num><bcl:text>Except as provided in subsection (3), within 15 days after the later of</bcl:text>
            <bcl:paragraph id="d2e3119"><bcl:num>a</bcl:num><bcl:text>the date the tenancy ends, and</bcl:text></bcl:paragraph>
            <bcl:paragraph id="d2e3128"><bcl:num>b</bcl:num><bcl:text>the date the landlord receives the tenant's forwarding address in writing,</bcl:text></bcl:paragraph>
            <bcl:text>the landlord must do one of the following:</bcl:text>
            <bcl:paragraph id="d2e3141"><bcl:num>c</bcl:num><bcl:text>repay any security deposit to the tenant;</bcl:text></bcl:paragraph>
          </bcl:subsection>
          <bcl:subsection id="d2e1026"><bcl:num>2) and (3</bcl:num><bcl:text>[Repealed 2023-47-66.]</bcl:text></bcl:subsection>
        </bcl:section>
      </bcl:division>
      <bcl:conseqhead><bcl:text>Repeal</bcl:text><bcl:num>39</bcl:num>
        <bcl:conseqnote><bcl:editorialnote><in:em>[Note: See Table of Legislative Changes for the status of section 39.]</in:em></bcl:editorialnote></bcl:conseqnote>
      </bcl:conseqhead>
      <bcl:section id="d2e9626"><bcl:marginalnote>Spent</bcl:marginalnote><bcl:num><in:em>105-116</in:em></bcl:num>
        <bcl:text><in:em>[Consequential amendments and repeal. Spent. 2002-78-105 to 116.]</in:em></bcl:text></bcl:section>
    </bcl:part>
  </act:content>
</act:act>"""

GONE_ACT = HEAD.format(attrs='id="00_96406REP_01" status="Repealed"') + """
  <act:title>Residential Tenancy Act</act:title><act:chapter>406</act:chapter><act:yearenacted revised="RSBC">1996</act:yearenacted>
  <act:repealedtext>[Repealed by the Residential Tenancy Act, SBC 2002, c. 78.]</act:repealedtext>
</act:act>"""

SPLIT = HEAD.format(attrs='isMulti="true" id="02057_00_multi"') + """
  <act:title>Business Corporations Act</act:title><act:chapter>57</act:chapter><act:yearenacted>2002</act:yearenacted>
  <act:content postfix="Part 1" id="02057_01"><bcl:part id="p1"><bcl:num>1</bcl:num><bcl:text>Interpretation and Application</bcl:text>
    <bcl:section id="s1"><bcl:marginalnote>Application</bcl:marginalnote><bcl:num>2</bcl:num><bcl:text>This Act applies to every company.</bcl:text></bcl:section></bcl:part></act:content>
  <act:content postfix="Part 2" id="02057_02"><bcl:part id="p2"><bcl:num>2</bcl:num><bcl:text>Incorporation</bcl:text>
    <bcl:section id="s2"><bcl:marginalnote>Incorporation</bcl:marginalnote><bcl:num>10</bcl:num>
      <bcl:subsection id="s2a"><bcl:num>1</bcl:num><bcl:text>One or more persons may form a company by</bcl:text>
        <bcl:paragraph id="s2b"><bcl:num>a</bcl:num><bcl:text>entering into an incorporation agreement,</bcl:text>
          <oasis:table><oasis:tgroup cols="2"><oasis:tbody><oasis:trow><oasis:entry><oasis:line>Item</oasis:line></oasis:entry><oasis:entry><oasis:line>Fee</oasis:line></oasis:entry></oasis:trow></oasis:tbody></oasis:tgroup></oasis:table>
        </bcl:paragraph></bcl:subsection></bcl:section></bcl:part></act:content>
</act:act>"""

LISTING = ("<root><document><CIVIX_DOCUMENT_TITLE>Residential Tenancy Act</CIVIX_DOCUMENT_TITLE><CIVIX_DOCUMENT_LOC>-- R --/Residential Tenancy Act [SBC 2002] c. 78/00_02078_01.xml</CIVIX_DOCUMENT_LOC>"
           "<CIVIX_DOCUMENT_ID>02078_01</CIVIX_DOCUMENT_ID><CIVIX_DOCUMENT_TYPE>document</CIVIX_DOCUMENT_TYPE></document>"
           "<dir><CIVIX_DOCUMENT_TITLE>Regulations</CIVIX_DOCUMENT_TITLE><CIVIX_DOCUMENT_ID>reg02078</CIVIX_DOCUMENT_ID><CIVIX_DOCUMENT_TYPE>dir</CIVIX_DOCUMENT_TYPE></dir></root>")


class BritishColumbia(unittest.TestCase):
    def test_acts(self):
        tmp = Path(tempfile.mkdtemp())
        (tmp / "src" / "acts").mkdir(parents=True)
        (tmp / "src" / "acts" / "02078_01.xml").write_text(RTA)
        (tmp / "src" / "acts" / "96406rep_01.xml").write_text(GONE_ACT)
        (tmp / "src" / "acts" / "02057_00_multi.xml").write_text(SPLIT)
        index = [{"folder": "02078", "title": "Residential Tenancy Act [SBC 2002] c. 78", "doc": "02078_01"},
                 {"folder": "96406", "title": "Residential Tenancy Act [RSBC 1996] c. 406", "doc": "96406rep_01"},
                 {"folder": "02057", "title": "Business Corporations Act [SBC 2002] c. 57", "doc": "02057_00_multi"}]
        (tmp / "src" / "index.json").write_text(json.dumps(index))
        manifest = bc.build(tmp / "src", tmp / "out")
        self.assertEqual((manifest["documents"], manifest["sections"]), (2, 4))
        self.assertIn("THESE MATERIALS ARE NOT AN OFFICIAL VERSION.", manifest["attribution"])
        text = (tmp / "out" / "acts" / "sbc-2002-c-78.md").read_text()
        self.assertIn("# Residential Tenancy Act, S.B.C. 2002, c. 78", text)
        self.assertIn("**Part 1 — Interpretation**", text)
        self.assertIn("**Part 3 — Rights and Obligations**\n\n**Division 1 — Deposits**", text)
        self.assertNotIn("Gone Part", text)
        self.assertIn('- "application for dispute resolution" means an application to the director under section 58 (1) [determining disputes];', text)
        block = fmt.section_block(text, "38")
        self.assertIn("## § 38 — Return of security deposit and pet damage deposit", block)
        self.assertIn("- (1) Except as provided in subsection (3), within 15 days after the later of\n  - (a) the date the tenancy ends, and", block)
        self.assertIn("\n  the landlord must do one of the following:\n  - (c) repay", block)
        for gone in ("Repealed", "Not in force", "Spent", "Table of Legislative Changes", "§ 20", "§ 105"):
            self.assertNotIn(gone, text)
        self.assertFalse((tmp / "out" / "acts" / "rsbc-1996-c-406.md").exists())
        split = (tmp / "out" / "acts" / "sbc-2002-c-57.md").read_text()
        self.assertIn("    | Item | Fee |", split)
        citations = json.loads((tmp / "out" / "citations.json").read_text())
        self.assertEqual(citations["acts/sbc-2002-c-78.md#38"], {"cite": "Residential Tenancy Act, S.B.C. 2002, c. 78, s. 38", "url": "https://www.bclaws.gov.bc.ca/civix/document/id/complete/statreg/02078_01#section38"})
        self.assertEqual(citations["acts/sbc-2002-c-57.md#10"]["url"], "https://www.bclaws.gov.bc.ca/civix/document/id/complete/statreg/02057_02#section10")
        self.assertEqual(fmt.check(tmp / "out", bc.SAMPLES[:1], 1), [])

    def test_listing(self):
        items = bc.entries(LISTING)
        self.assertEqual([i["kind"] for i in items], ["document", "dir"])
        self.assertEqual(bc.act_document(Path(tempfile.mkdtemp()), "286269762/02078/", items), "02078_01")


if __name__ == "__main__":
    unittest.main()
