"""Builds tiny New York law trees in the Open Legislation API format and checks sections, wrapped lines, repealed documents and citations."""
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from lawcorpus import fmt  # noqa: E402
from lawcorpus.states import ny  # noqa: E402


def node(kind, location, level, title, text=None, children=(), repealed=False):
    return {"lawId": "GOB", "locationId": location, "title": title, "docType": kind, "docLevelId": level, "activeDate": "2019-06-14",
            "repealedDate": "2020-01-01" if repealed else None, "repealed": repealed, "text": text,
            "documents": {"items": list(children), "size": len(children)}}


GOB = {
    "lawVersion": {"lawId": "GOB", "activeDate": "2026-11-20"},
    "info": {"lawId": "GOB", "name": "General Obligations", "lawType": "CONSOLIDATED", "chapter": "24-A"},
    "documents": node("CHAPTER", "-CH24-A", "24-A", "General Obligations", "Article 7. Obligations relating to property received as security. (§§ 7-101 - 7-110.)", [
        node("ARTICLE", "A7", "7", "OBLIGATIONS RELATING TO PROPERTY RECEIVED AS SECURITY",
             "ARTICLE 7\nOBLIGATIONS RELATING TO PROPERTY RECEIVED AS SECURITY\nSection 7-108. Security deposits; residential premises.", [
                 node("SECTION", "7-108", "7-108", "Security deposits; residential premises",
                      "  § 7-108. Security deposits; residential premises. 1-a. (a) No deposit or\nadvance shall exceed the amount of one month's rent under such contract,\nas set in nineteen seventy-\nfour.\n"
                      "  (b) The landlord shall return the deposit within fourteen days.\n  * NB Effective until June 15, 2099"),
                 node("SECTION", "7-109", "7-109", "Interest", "  § 7-109. Interest. Old text.", repealed=True),
             ]),
        node("ARTICLE", "A8", "8", "GONE", "ARTICLE 8\nGONE", [node("SECTION", "8-101", "8-101", "Old", "  § 8-101. Old. Text.", repealed=True)]),
    ]),
}
RPP = {
    "info": {"lawId": "RPP", "name": "Real Property", "lawType": "CONSOLIDATED", "chapter": "50"},
    "documents": node("CHAPTER", "-CH50", "50", "Real Property", None, [
        node("SECTION", "235-B", "235-B", "Warranty of habitability",
             "  § 235-b. Warranty of habitability. 1. In every written or oral lease the\nlandlord shall be deemed to covenant that the premises are fit for human\nhabitation."),
    ]),
}
BLOCK = {"info": {"lawId": "LEH", "name": "Local Emergency Housing Rent Control Act", "lawType": "UNCONSOLIDATED", "chapter": ""},
         "documents": node("CHAPTER", "-CH", "", "Local Emergency Housing Rent Control Act", "Section 1. Short title. This act shall be known.")}


class NewYork(unittest.TestCase):
    def test_laws(self):
        tmp = Path(tempfile.mkdtemp())
        src, out = tmp / "src", tmp / "out"
        src.mkdir()
        (src / "laws.json").write_text(json.dumps({"items": []}))
        for law_id, tree in (("GOB", GOB), ("RPP", RPP), ("LEH", BLOCK)):
            (src / f"{law_id}.json").write_text(json.dumps(tree))
        manifest = ny.build(src, out)
        self.assertEqual(manifest["sections"], 2)
        text = (out / "GOB.md").read_text()
        self.assertIn("# New York General Obligations Law", text)
        self.assertIn("**Article 7: Obligations Relating to Property Received As Security**", text)
        self.assertNotIn("Article 8", text)
        block = fmt.section_block(text, "7-108")
        self.assertIn("## § 7-108 — Security deposits; residential premises", block)
        self.assertIn("1-a. (a) No deposit or advance shall exceed the amount of one month's rent under such contract, as set in nineteen seventy-four.", block)
        self.assertIn("(b) The landlord shall return", block)
        self.assertIn("* NB Effective until June 15, 2099", block)
        self.assertNotIn("Section 7-108.", text)
        self.assertIsNone(fmt.section_block(text, "7-109"))
        self.assertFalse((out / "LEH.md").exists())
        citations = json.loads((out / "citations.json").read_text())
        self.assertEqual(citations["GOB.md#7-108"], {"cite": "N.Y. Gen. Oblig. Law § 7-108", "url": "https://www.nysenate.gov/legislation/laws/GOB/7-108"})
        self.assertEqual(citations["RPP.md#235-b"]["cite"], "N.Y. Real Prop. Law § 235-b")
        self.assertIn("fit for human habitation", fmt.section_block((out / "RPP.md").read_text(), "235-b"))

    def test_key_required(self):
        with mock.patch.dict(os.environ, {"NY_API_KEY": ""}):
            with self.assertRaises(SystemExit):
                ny.fetch(tempfile.mkdtemp())


if __name__ == "__main__":
    unittest.main()
