"""Builds a tiny Oklahoma title from pdftotext output and checks the contents are skipped, wrapped lines and headings are joined, page headers and history are left out."""
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from lawcorpus.states import ok  # noqa: E402

TEXT = """OKLAHOMA STATUTES
TITLE 41. LANDLORD AND TENANT
§41-115. Damage or security deposits. ............................................. 22
§41-116. Person to accept service or notice - Identity of owner
and manager. .......................................................................... 23
§41-117. Repealed by Laws 1980, c. 1, § 2. ........................................ 24

§41-115. Damage or security deposits.
A. Any damage or security deposit required by a landlord of a tenant must be kept in
an escrow account for the tenant.
\fOklahoma Statutes - Title 41. Landlord and Tenant

Page 23

B. Upon termination of the tenancy, any security deposit may be applied to rent:
1.

The rent owed; or

2. Damages.
Added by Laws 1978, c. 257, § 15, eff. Oct. 1, 1978. Amended by Laws 1980, c. 168, § 2, eff.
Oct. 1, 1980.

§41-116. Person to accept service or notice - Identity of owner
and manager.
A. The lessor shall identify who accepts service.
Added by Laws 1978, c. 257, § 16.

§41-117. Repealed by Laws 1980, c. 1, § 2.
"""


class Oklahoma(unittest.TestCase):
    def test_title(self):
        tmp = Path(tempfile.mkdtemp())
        src, out = tmp / "src", tmp / "out"
        src.mkdir()
        (src / "os41.txt").write_text(TEXT)
        manifest = ok.build(src, out)
        self.assertEqual(manifest["sections"], 2)
        text = (out / "title-41.md").read_text()
        self.assertIn("# Oklahoma Statutes Title 41 (Landlord And Tenant)", text)
        self.assertIn("## § 41-115 — Damage or security deposits", text)
        self.assertIn("A. Any damage or security deposit required by a landlord of a tenant must be kept in an escrow account for the tenant.", text)
        self.assertIn("1. The rent owed; or\n2. Damages.", text)
        self.assertIn("## § 41-116 — Person to accept service or notice - Identity of owner and manager", text)
        self.assertNotIn("Page 23", text)
        self.assertNotIn("Oklahoma Statutes - Title", text)
        self.assertNotIn("Added by Laws", text)
        self.assertEqual(text.count("## § 41-115"), 1)
        citation = json.loads((out / "citations.json").read_text())["title-41.md#41-115"]
        self.assertEqual(citation["cite"], "Okla. Stat. tit. 41, § 115")


if __name__ == "__main__":
    unittest.main()
