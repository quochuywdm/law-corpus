"""Builds a tiny Kentucky index, chapter page and section texts in the source format and checks sections, notes removal and citations."""
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from lawcorpus import fmt  # noqa: E402
from lawcorpus.states import ky  # noqa: E402

INDEX = ('<div id="Panel1"><span><ul><li><span id="title">TITLE XXXII CIVIL PROCEDURE </span><p></p></li><ul type="square">'
         '<li><a class="chapter" href="chapter.aspx?id=39159">CHAPTER 383 LANDLORD AND TENANT </a></li>'
         '<li><a class="chapter" >CHAPTER 384 (Not yet utilized.) </a></li></ul></span></div>')
CHAPTER = ('<div id="Panel1"><span class="bod"><div class="heading_text">Uniform Residential Landlord and Tenant Act </div><br><ul>'
           '<li><p><a class="statute" href="statute.aspx?id=35733">.580  Security deposits. </a></p></li>'
           '<li><p><a class="statute" href="statute.aspx?id=35723">.530  Repealed, 1984. </a></p></li>'
           '<li><p><a class="statute" href="statute.aspx?id=35740">.615  Notice to landlord of noncompliance -- Termination of rental agreement -- Remedies. </a></p></li>'
           '</ul></span></div>')
SECURITY = """383.580 Security deposits.
(1)   All landlords of residential property requiring security deposits prior to occupancy
      shall be required to deposit all tenants' security deposits in an account used only for
      that purpose.
(4)   No landlord shall be entitled to retain any portion of a security deposit if the
      security deposit was not deposited in a separate account as required by subsection
      (1) of this section and if the initial and final damage listings required by subsections
      (2) and (3) of this section are not provided.
         Effective: July 13, 1984
         History: Repealed and reenacted 1984 Ky. Acts ch. 176, sec. 16, effective July 13,
             1984.
"""
LONG = """383.615       Notice to landlord of noncompliance -- Termination of rental
     agreement -- Remedies.
If the landlord fails to comply with the rental agreement the tenant may deliver a
written notice.
The tenant may also recover damages.
         History: Created 1984 Ky. Acts ch. 145, sec. 17.
         Legislative Research Commission Note (7/13/84). This note is not law.
"""
REPEALED = """383.530 Repealed, 1984.
             Catchline at repeal: Old rule.
             History: Repealed 1984 Ky. Acts ch. 145, sec. 1.
"""


class Kentucky(unittest.TestCase):
    def test_chapter(self):
        tmp = Path(tempfile.mkdtemp())
        src, out = tmp / "src", tmp / "out"
        (src / "s").mkdir(parents=True)
        (src / "index.html").write_text(INDEX)
        (src / "chapter-39159.html").write_text(CHAPTER)
        (src / "s" / "35733.txt").write_text(SECURITY)
        (src / "s" / "35723.txt").write_text(REPEALED)
        (src / "s" / "35740.txt").write_text(LONG)
        manifest = ky.build(src, out)
        self.assertEqual(manifest["sections"], 2)
        text = (out / "ch-383.md").read_text()
        self.assertIn("**Uniform Residential Landlord and Tenant Act**", text)
        block = fmt.section_block(text, "383.580")
        self.assertIn("## § 383.580 — Security deposits", block)
        self.assertIn("deposits in an account used only for that purpose.", block)
        # A line that starts with a cross-reference is joined, not taken for item (1).
        self.assertIn("as required by subsection (1) of this section and if the initial and final damage listings required by subsections (2) and (3) of this section are not provided.", block)
        self.assertNotIn("Effective:", block)
        self.assertNotIn("History:", block)
        self.assertNotIn("383.530", text)
        long = fmt.section_block(text, "383.615")
        self.assertIn("— Notice to landlord of noncompliance -- Termination of rental agreement -- Remedies", long)
        self.assertIn("may deliver a written notice.", long)
        self.assertIn("\nThe tenant may also recover damages.", long)
        self.assertNotIn("This note is not law", long)
        citation = json.loads((out / "citations.json").read_text())["ch-383.md#383.580"]
        self.assertEqual(citation["cite"], "Ky. Rev. Stat. § 383.580")
        self.assertEqual(citation["url"], "https://apps.legislature.ky.gov/law/statutes/statute.aspx?id=35733")


if __name__ == "__main__":
    unittest.main()
