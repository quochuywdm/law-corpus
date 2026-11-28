"""Builds tiny samples in each US state's source format and checks sections, history removal and citations."""
import json
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from lawcorpus import fmt  # noqa: E402
from lawcorpus.states import de, me, mn, nd, sd, va, wy  # noqa: E402


class States(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.src = self.tmp / "src"
        self.src.mkdir()
        self.out = self.tmp / "out"

    def citations(self):
        return json.loads((self.out / "citations.json").read_text())

    def block(self, rel, sid):
        return fmt.section_block((self.out / rel).read_text(), sid)

    def test_south_dakota(self):
        html = ("<html><body><p>CHAPTER 9-9</p><p>EXAMPLES</p><p>9-9-1 Table of contents line.</p>"
                "<p>9-9-1. First rule.</p><p>A tenant may ask for the deposit back.</p><p>Source: SL 1999, ch 1.</p>"
                "<p>9-9-2. Repealed by SL 2006, ch 130, § 1.</p></body></html>")
        (self.src / "9-9.json").write_text(json.dumps({"CatchLine": "EXAMPLES", "Html": html}))
        manifest = sd.build(self.src, self.out)
        self.assertEqual(manifest["sections"], 1)
        block = self.block("ch-9-9.md", "9-9-1")
        self.assertIn("deposit back", block)
        self.assertNotIn("Source:", block)
        self.assertEqual(self.citations()["ch-9-9.md#9-9-1"]["cite"], "S.D. Codified Laws § 9-9-1")

    def test_delaware(self):
        page = ('<div id="TitleHead"><h1>TITLE 25</h1><h3>CHAPTER 55. Tenant Obligations</h3><h4></h4></div><div id="CodeBody">'
                '<div class="Section"><div class="SectionHead" id="5501">§ 5501. Tenant obligations; rent.</div>'
                '<p class="subsection">(a) Rent shall be payable at the time agreed.</p><a href="x">70 Del. Laws, c. 513</a>; </div>'
                '<div class="Section"><div class="SectionHead" id="5502">§ 5502. [Repealed.]</div></div></div>')
        (self.src / "title25-c055.html").write_text(page)
        manifest = de.build(self.src, self.out)
        self.assertEqual(manifest["sections"], 1)
        self.assertNotIn("Del. Laws", self.block("title25-c055.md", "5501"))
        self.assertIn("Chapter 55. Tenant Obligations", (self.out / "title25-c055.md").read_text())
        self.assertEqual(self.citations()["title25-c055.md#5501"]["url"], "https://delcode.delaware.gov/title25/c055/index.html#5501")

    def test_minnesota(self):
        page = ('<div class="sr" id="stat.9Z.0001"><b>9Z.0001</b> MS 2006 [Renumbered 15.001]</div>'
                '<h1 class="fgh">DEFINITIONS</h1><div class="section" id="stat.9Z.01"><h1 class="shn">9Z.01 SECURITY DEPOSITS.</h1>'
                '<div class="subd"><h2 class="subd_no">Subd. 2.<span class="headnote">Interest.</span></h2><p>The landlord shall pay interest.</p></div></div>'
                '<div class="history"><h2>History: </h2><p class="first">1999 c 199</p></div>')
        (self.src / "9Z.html").write_text(page)
        (self.src / "chapters.tsv").write_text("9Z\tLANDLORD AND TENANT\n")
        manifest = mn.build(self.src, self.out)
        self.assertEqual(manifest["sections"], 1)
        text = (self.out / "ch-9Z.md").read_text()
        self.assertIn("Subd. 2. Interest.", text)
        self.assertNotIn("1999 c 199", text)
        self.assertIn("Landlord and Tenant", text)
        self.assertIn("**Definitions**", text)

    def test_virginia(self):
        page = ("<span id='va_code' class=\"content\"><h2>Property</h2><h3>Chapter 12. Landlord and Tenant Act.</h3><h3>Article 1. General.</h3>"
                "<b>§ 55.1-1226. Security deposits.</b><p>A. No landlord may demand two months' periodic rent.</p><p>1974, c. 680, § 55-248.15; 2019, c. 712.</p>"
                "<b>§ 55.1-1227. Repealed.</b><p>Repealed by Acts 2020, c. 1.</p></span></article>")
        (self.src / "title55.1.html").write_text(page)
        manifest = va.build(self.src, self.out)
        self.assertEqual(manifest["sections"], 1)
        block = self.block("title55.1/ch-12.md", "55.1-1226")
        self.assertIn("periodic rent", block)
        self.assertNotIn("1974, c. 680", block)
        self.assertEqual(self.citations()["title55.1/ch-12.md#55.1-1226"]["cite"], "Va. Code § 55.1-1226")

    def test_north_dakota(self):
        raw = ("CHAPTER 47-16\nLEASING OF REAL PROPERTY\n47-16-01. Leasing of real property - Definition.\nLeasing is a contract by which one gives\nto another the temporary possession.\n"
               "Page No. 1\n\f47-16-03. Filing farm lease - Waiver of rights on\nfailure to file.\n1. When a lease of a farm\nis filed.\n2. The failure to file.\n47-16-04. Repealed by S.L. 1985, ch. 82, § 175.\n")
        (self.src / "t47c16.txt").write_text(raw)
        manifest = nd.build(self.src, self.out)
        self.assertEqual(manifest["sections"], 2)
        block = self.block("ch-47-16.md", "47-16-01")
        self.assertIn("one gives to another the temporary possession", block)
        self.assertNotIn("Page No.", (self.out / "ch-47-16.md").read_text())
        self.assertIn("Waiver of rights on failure to file", (self.out / "ch-47-16.md").read_text())
        self.assertIn("1. When a lease of a farm is filed.", self.block("ch-47-16.md", "47-16-03"))

    def test_wyoming(self):
        raw = ("                 TITLE 1 - CODE OF CIVIL PROCEDURE\n\n       CHAPTER 6 - PROCESS\n\n"
               "     1-6-102.   Service of process when sheriff is an interested\nparty.\n\nWhen the sheriff is a party, process shall be\n\ndirected to another person.\n"
               "    1-6-103.    Repealed by Laws 1986, ch. 24, § 2.\n\n     1-6-104. Duties of sheriff.\n\n     (a) The sheriff shall execute every summons.\n")
        (self.src / "title01.txt").write_text(raw)
        manifest = wy.build(self.src, self.out)
        self.assertEqual(manifest["sections"], 2)
        text = (self.out / "title01/ch-6.md").read_text()
        self.assertIn("## § 1-6-102 — Service of process when sheriff is an interested party", text)
        self.assertIn("shall be directed to another person", self.block("title01/ch-6.md", "1-6-102"))
        self.assertIn("(a) The sheriff shall execute", self.block("title01/ch-6.md", "1-6-104"))

    def test_maine(self):
        paragraphs = ["CHAPTER 710-B", "CABLE TELEVISION", "§6041.  Installation; consent of building owner required",
                      "1.  Installation.  A tenant in a multiple dwelling unit may subscribe.  [PL 2007, c. 57, §1 (AMD).]",
                      "SECTION HISTORY", "PL 1987, c. 294 (NEW).", "§6042.  (REPEALED)", "SECTION HISTORY", "PL 1990, c. 1 (RP).",
                      "The State of Maine claims a copyright in its codified statutes."]
        body = "".join(f"<w:p><w:r><w:t>{p}</w:t></w:r></w:p>" for p in paragraphs)
        with zipfile.ZipFile(self.src / "title14-ch710-B.docx", "w") as z:
            z.writestr("word/document.xml", f"<w:document><w:body>{body}</w:body></w:document>")
        manifest = me.build(self.src, self.out)
        self.assertEqual(manifest["sections"], 1)
        block = self.block("title14/ch-710-B.md", "6041")
        self.assertIn("multiple dwelling unit may subscribe.", block)
        self.assertNotIn("[PL", block)
        self.assertNotIn("PL 1987", block)
        self.assertIn("reserved by the State of Maine", manifest["attribution"])


if __name__ == "__main__":
    unittest.main()
