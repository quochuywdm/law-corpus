"""Builds a tiny New Jersey statutes download (STATUTES.RTF in a zip) and checks sections, source-note removal and citations."""
import json
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from lawcorpus import fmt  # noqa: E402
from lawcorpus.states import nj  # noqa: E402

BODY = "\\pard {\\b0\\i0\\f0\\fs24\\cf0\\nosupersub "
RTF = ("{\\rtf \\ansi \\deff0 {\\stylesheet{\\s0 Normal;}{\\s2\\b Title;}{\\s3\\b Headnotes;}{\\s4 \nHeading 2;}}\n"
       "\\pard\\plain \\s1 {\\b NEW JERSEY GENERAL AND PERMANENT STATUTES\\line (UPDATED THROUGH P.L.2026, c.50)\n\\par }\\pard \n"
       "\\par \\pard \\s2 {\\*\\bkmkstart TITLE 46}{\\*\\bkmkend TITLE 46}{\\b TITLE 46         PROPERTY\n\\par }\\pard \n"
       "\\par \\pard \\s3 {\\b 46:8-21.1 Return of deposit; displaced tenant.\n\\par }"
       + BODY + " \\line \\tab 3.\\tab Within 30 days after the termination of the tenant\\'92s lease, the owner shall return the sum so depo\nsited.\\line \\line "
       "\\tab Within five business days after:\\line \\line \\tab a.\\tab the tenant is displaced; or\\line \\line "
       "\\tab L.1971, c.223, s.3; amended 2010, c.34, s.11.\\line \\line 46:8-21.2 Limitation on amount of deposit.\\line "
       "\\tab 4.\\tab An owner may not require more than 1 1/2 times 1 month's rent.\\line \\line \\tab L.1971,c.223,s.4.\\line \n\\par }"
       "\\pard \\s3 {\\b 46:8-21.9\\tab Repealed\n\\par }" + BODY + "\\tab L.1990, c.1, s.1.\\line \n\\par }"
       "\\pard \\s3 {\\b 46:8-22.  Enforcement\n\\par }"
       "\\pard \\s4 {\\fs24 46:8-22.  The Attorney General shall enforce this act.\n\\par }"
       + BODY + "     Amended by L.1946, c. 97, p. 320, s. 1.\\line \n\\par }}")


class NewJersey(unittest.TestCase):
    def test_download(self):
        tmp = Path(tempfile.mkdtemp())
        src, out = tmp / "src", tmp / "out"
        src.mkdir()
        with zipfile.ZipFile(src / "STATUTES-TEXT.zip", "w") as z:
            z.writestr("STATUTES.TXT", "plain text is not read")
            z.writestr("STATUTES.RTF", RTF.encode("cp1252"))
        manifest = nj.build(src, out)
        self.assertEqual(manifest["sections"], 3)
        text = (out / "title46/ch-8.md").read_text()
        self.assertIn("# New Jersey Statutes Title 46 (Property), Chapter 8", text)
        block = fmt.section_block(text, "46:8-21.1")
        self.assertIn("## § 46:8-21.1 — Return of deposit; displaced tenant", block)
        self.assertIn("3. Within 30 days after the termination of the tenant’s lease, the owner shall return the sum so deposited.", block)
        self.assertIn("a. the tenant is displaced; or", block)
        self.assertNotIn("L.1971", text)
        self.assertNotIn("Amended by", text)
        self.assertIn("1 1/2 times 1 month's rent", fmt.section_block(text, "46:8-21.2"))
        self.assertIsNone(fmt.section_block(text, "46:8-21.9"))
        self.assertEqual(fmt.section_block(text, "46:8-22").splitlines()[2], "The Attorney General shall enforce this act.")
        citation = json.loads((out / "citations.json").read_text())["title46/ch-8.md#46:8-21.1"]
        self.assertEqual(citation["cite"], "N.J. Stat. Ann. § 46:8-21.1")
        self.assertEqual(citation["url"], nj.VIEWER)


if __name__ == "__main__":
    unittest.main()
