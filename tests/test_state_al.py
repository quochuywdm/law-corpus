"""Builds a tiny Alabama chapter from an outline string and a print answer in the ALISON API's shape and checks headings, versions and citations."""
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from lawcorpus import fmt  # noqa: E402
from lawcorpus.states import al  # noqa: E402

OUTLINE = ("†∫codeId†title†sectionRange†effectiveDate∫35†Title 35 Property.∫31855†Chapter 9A Uniform Residential Landlord and Tenant Act.†§35-9A-101 to §35-9A-603"
           "∫31856†Article 1 General Provisions. Repealed†§35-9A-101 to §35-9A-102∫31857†Section 35-9A-101 Short Title. Repealed"
           "∫31858†Article 2 Landlord Obligations.†§35-9A-201 to §35-9A-202∫31859†Division 1 Deposits.†§35-9A-201∫31860†Section 35-9A-201 Security Deposits; Prepaid Rent."
           "∫31861†Section 35-9A-202 Disclosure.∫11†Title 11 Counties and Municipal Corporations.∫4235†Title 1 Provisions Applicable to Counties Only.†§11-1-1 to §11-32-33"
           "∫4236†Chapter 1 General Provisions.†§11-1-1 to §11-1-20∫4237†Section 11-1-1 Counties Are Bodies Corporate.")
CHAPTER = {"data": {"sections": {"data": [
    {"displayId": "35-9A-101", "catchLine": "Short Title.", "effectiveDate": None, "supersessionDate": None, "content": "<p>Repealed by Act 2020-1, &sect;1.</p>"},
    {"displayId": "35-9A-201", "catchLine": "Security Deposits; Prepaid Rent.", "effectiveDate": None, "supersessionDate": None,
     "content": "<p>(a) A landlord may not demand or receive money as security, in an amount in excess of one month&rsquo;s periodic rent.</p><p><!--StartFragment-->(b) Upon termination.<!--EndFragment--></p>"},
    {"displayId": "35-9A-202", "catchLine": "Disclosure.", "effectiveDate": None, "supersessionDate": "2020-01-01", "content": "<p>Old text.</p>"},
    {"displayId": "35-9A-202", "catchLine": "Disclosure. (Effective January 1, 2027)", "effectiveDate": "2027-01-01", "supersessionDate": None, "content": "<p>New text.</p>"},
]}}}


class Alabama(unittest.TestCase):
    def test_chapter(self):
        tmp = Path(tempfile.mkdtemp())
        src, out = tmp / "src", tmp / "out"
        src.mkdir()
        (src / "outline.json").write_text(json.dumps({"data": {"titles": OUTLINE}}, ensure_ascii=False), encoding="utf-8")
        (src / "chapter-31855.json").write_text(json.dumps(CHAPTER), encoding="utf-8")
        docs = al.documents(al.outline_rows(OUTLINE))
        self.assertEqual([d["codeId"] for d in docs], ["31855", "4236"])
        manifest = al.build(src, out)
        self.assertEqual(manifest["sections"], 2)
        text = (out / "title-35/ch-9A.md").read_text()
        self.assertIn("# Code of Alabama Title 35 (Property), Chapter 9A. Uniform Residential Landlord and Tenant Act", text)
        self.assertNotIn("Article 1", text)
        self.assertIn("**Article 2 Landlord Obligations**", text)
        self.assertIn("**Division 1 Deposits**", text)
        self.assertIn("## § 35-9A-201 — Security Deposits; Prepaid Rent", text)
        block = fmt.section_block(text, "35-9A-201")
        self.assertIn("one month’s periodic rent.", block)
        self.assertIn("(b) Upon termination.", block)
        self.assertNotIn("Old text", text)
        self.assertIn("New text.", fmt.section_block(text, "35-9A-202"))
        citations = json.loads((out / "citations.json").read_text())
        self.assertEqual(citations["title-35/ch-9A.md#35-9A-201"]["cite"], "Ala. Code § 35-9A-201")
        self.assertEqual(citations["title-35/ch-9A.md#35-9A-201"]["url"], "https://alison.legislature.state.al.us/code-of-alabama?section=35-9A-201")
        self.assertEqual(citations["title-35/ch-9A.md#35-9A-202"]["url"], "https://alison.legislature.state.al.us/code-of-alabama?section=35-9A-202&version=2027-01-01")


if __name__ == "__main__":
    unittest.main()
