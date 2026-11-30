"""Builds a tiny state from rows shaped like RegLab's copy of Justia and checks line joining, history notes, headings repeated in the text, groups and citations."""
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from lawcorpus.states import reglab, registry  # noqa: E402

TOP = "Justia›US Law›US Codes and Statutes›Arkansas Code›Arkansas Code of 1987 (2023)›Title 18 - PROPERTY (§§ 18-1-101 — 18-70-104)›Subtitle 2 - LANDLORD AND TENANT (§§ 18-16-101 — 18-17-913)›Chapter 16 - LANDLORD AND TENANT (§§ 18-16-101 — 18-16-1501)"
URL = "https://law.justia.com/codes/arkansas/title-18/subtitle-2/chapter-16/"
ROWS = [
    {"url": URL + "subchapter-3/section-18-16-304/", "state": "AR", "path": TOP + "›Subchapter 3 - SECURITY DEPOSITS (§§ 18-16-301 — 18-16-306)›Section 18-16-304 - Maximum amount",
     "content": "A landlord may not demand or receive a security deposit in excess of two (2) months periodic rent, except as provided in §\n18-16-305\n(b)\n.\nAmended by Act 2019, No. 315,§ 1.\nActs 1977, No. 476, § 4; A.S.A. 1947, § 50-1104."},
    {"url": URL + "subchapter-3/section-18-16-305/", "state": "AR", "path": TOP + "›Subchapter 3 - SECURITY DEPOSITS (§§ 18-16-301 — 18-16-306)›Section 18-16-305 - Refund required - Exceptions",
     "content": "(a)\n(1)\nWithin sixty (60) days of termination of the tenancy, money held as security shall be returned to the tenant.\n(2)\nThe money may be applied to rent under §§\n18-16-301\nand\n18-16-303\n-\n18-16-306\n.\n(b)\nIt is due: Provided\n, That the tenant gave notice."},
    {"url": URL + "subchapter-3/section-18-16-306/", "state": "AR", "path": TOP + "›Subchapter 3 - SECURITY DEPOSITS (§§ 18-16-301 — 18-16-306)›Section 18-16-306 - [Repealed]",
     "content": "Repealed by Act 2007, No. 1."},
]
NEW_YORK = {"url": "https://law.justia.com/codes/new-york/abp/article-1/101/", "state": "NY", "path": "Justia›US Law›US Codes and Statutes›New York Laws›2023 New York Laws›ABP - Abandoned Property›Article 1 - Short Title; Definitions›101 - Short Title.",
            "content": "§ 101.  Short  title.  This chapter shall be known and may be cited as\r\n  the \"Abandoned Property Law.\""}

WHOLE_LAW = {"url": "https://law.justia.com/codes/new-york/etp/", "state": "NY", "path": "Justia›US Law›US Codes and Statutes›New York Laws›2023 New York Laws›ETP - Emergency Tenant Protection Act 576/74",
             "content": "§ 4. The emergency tenant protection act is hereby enacted to read as follows:\nSection 1. Short title.\n§ 1. Short title. This act shall be known as the\r\n  emergency tenant protection act.\n§ 2. Legislative finding. The legislature hereby finds a public emergency."}


def build(code, rows):
    tmp = Path(tempfile.mkdtemp())
    (tmp / "src").mkdir()
    (tmp / "src" / "rows.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows))
    manifest = reglab.State(code).build(tmp / "src", tmp / "out")
    return manifest, tmp / "out"


class RegLab(unittest.TestCase):
    def test_arkansas(self):
        manifest, out = build("ar", ROWS)
        self.assertEqual(manifest["sections"], 2)
        text = (out / "title-18" / "subtitle-2" / "chapter-16.md").read_text()
        self.assertIn("# Arkansas Code Title 18 (Property), Subtitle 2 (Landlord and Tenant), Chapter 16 (Landlord and Tenant)", text)
        self.assertIn("**Subchapter 3. Security Deposits**", text)
        self.assertIn("in excess of two (2) months periodic rent, except as provided in § 18-16-305(b).\n", text)
        self.assertIn("(a) (1) Within sixty (60) days", text)
        self.assertIn("rent under §§ 18-16-301 and 18-16-303 - 18-16-306.\n(b) It is due: Provided, That the tenant gave notice.", text)
        for left_out in ("Amended by", "A.S.A.", "18-16-306 —"):
            self.assertNotIn(left_out, text)
        citation = json.loads((out / "citations.json").read_text())["title-18/subtitle-2/chapter-16.md#18-16-304"]
        self.assertEqual(citation, {"cite": "Ark. Code Ann. § 18-16-304", "url": URL + "subchapter-3/section-18-16-304/"})

    def test_new_york(self):
        manifest, out = build("ny", [NEW_YORK])
        text = (out / "abp" / "article-1.md").read_text()
        self.assertIn("# New York Abandoned Property Law, Article 1 (Short Title; Definitions)", text)
        self.assertIn("## § 101 — Short Title\n\nThis chapter shall be known and may be cited as the \"Abandoned Property Law.\"", text)
        self.assertEqual(json.loads((out / "citations.json").read_text())["abp/article-1.md#101"]["cite"], "N.Y. Abandoned Property Law § 101")

    def test_new_york_whole_law(self):
        manifest, out = build("ny", [WHOLE_LAW])
        text = (out / "etp.md").read_text()
        self.assertIn("# New York Emergency Tenant Protection Act\n", text)
        self.assertIn("## § 1 — Short title\n\nThis act shall be known as the emergency tenant protection act.", text)
        self.assertNotIn("hereby enacted", text)
        self.assertEqual(json.loads((out / "citations.json").read_text())["etp.md#2"]["cite"], "N.Y. Emergency Tenant Protection Act § 2")

    def test_registry(self):
        self.assertIsInstance(registry.module("ga"), reglab.State)
        self.assertEqual(registry.module("ny").SAMPLES[0][0], "N.Y. Penal Law § 125.25")


if __name__ == "__main__":
    unittest.main()
