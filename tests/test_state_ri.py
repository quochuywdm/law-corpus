"""Builds a tiny Rhode Island statutes tree in the source format and checks sections, history removal, repealed numbers and citations."""
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from lawcorpus import fmt  # noqa: E402
from lawcorpus.states import ri  # noqa: E402

TITLE = """<HTML><BODY><CENTER><H1>TITLE 34<BR>
Property </H1><H2>Index Of Chapters </H2></CENTER><UL>
<LI><A HREF="34-18/INDEX.HTM"><B>CHAPTER 34-18  Residential Landlord and Tenant Act </B></A><BR><BR>
<LI><A HREF="34-36.1/INDEX.HTM"><B>CHAPTER 34-36.1  Condominium Law </B></A><BR><BR></UL></BODY></HTML>"""
CHAPTER = """<body><div><h2><center>Chapter 18<br>Residential Landlord and Tenant Act</center></h2></div>
<center><h3>Index of Sections</h3></center>
<p><a href="34-18-19.htm">§&nbsp;34-18-19.&nbsp;Security deposits.</a></p>
<p><a href="34-18-20.htm">§&nbsp;34-18-20.&nbsp;Repealed.</a></p></body>"""
SECTION = """<body><div><h1><center>Title 34<br>Property</center></h1></div>
<div><h2><center>Chapter 18<br>Residential Landlord and Tenant Act</center></h2></div>
<p><center><h3>R.I. Gen. Laws § 34-18-19</h3></center></p>
<div><p style="margin-left:0px"><b>§&nbsp;34-18-19.&nbsp;Security deposits.</b></p>
<p style="margin-left:0px"><b>(a)</b>&nbsp;A landlord may not demand or receive a security deposit, however denominated, in an
   amount or value in excess of one month’s periodic rent.
</p>
<div><p>History of Section.<br>P.L. 1986, ch. 200, § 2; P.L. 2015, ch. 125, § 1.</p></div></div></body>"""
REPEALED = """<body><p><center><h3>R.I. Gen. Laws § 34-18-20</h3></center></p>
<div><p style="margin-left:0px"><b>§&nbsp;34-18-20.&nbsp;Repealed.</b></p><div><p>History of Section.<br>P.L. 1986, ch. 200.</p></div></div></body>"""
CONDO = """<body><div><h2><center>Chapter 36.1<br>Condominium Law</center></h2></div><center><h3>Index of Articles</h3></center>
<p><a href="34-IV/INDEX.htm">Article IV&nbsp;Protection of Condominium Purchasers</a></p></body>"""
ARTICLE = """<body><div><h3><center>Article IV<br>Protection of Condominium Purchasers</center></h3></div>
<p><a href="34-36.1-4.08.htm">§&nbsp;34-36.1-4.08.&nbsp;Purchaser’s rights to cancel.</a></p></body>"""
OLD_STYLE = ("<body><center><h3><center>R.I. Gen. Laws \xa7 34-36.1-4.08</center></h3></center><br><br><b><b>\xa7&nbsp;34-36.1-4.08.</b>&nbsp;"
             "<b>Purchaser&#x2019;s rights to cancel.</b></b><br><br>A purchaser may cancel within fifteen (15) days.<br><br>History of Section.<br>P.L. 1982, ch. 329.</body>")


class RhodeIsland(unittest.TestCase):
    def test_tree(self):
        tmp = Path(tempfile.mkdtemp())
        src, out = tmp / "src", tmp / "out"
        files = {
            "titles.txt": "34\n",
            "TITLE34/INDEX.HTM": TITLE,
            "TITLE34/34-18/INDEX.htm": CHAPTER,
            "TITLE34/34-18/34-18-19.htm": SECTION,
            "TITLE34/34-18/34-18-20.htm": REPEALED,
            "TITLE34/34-36.1/INDEX.htm": CONDO,
            "TITLE34/34-36.1/34-IV/INDEX.htm": ARTICLE,
        }
        for name, content in files.items():
            (src / name).parent.mkdir(parents=True, exist_ok=True)
            (src / name).write_text(content, encoding="utf-8")
        # Older section pages are Windows-1252 and use <br> instead of <p>.
        (src / "TITLE34/34-36.1/34-IV/34-36.1-4.08.htm").write_bytes(OLD_STYLE.encode("cp1252"))
        manifest = ri.build(src, out)
        self.assertEqual(manifest["sections"], 2)
        text = (out / "title34/ch-34-18.md").read_text()
        self.assertIn("# Rhode Island General Laws Title 34 (Property), Chapter 34-18. Residential Landlord and Tenant Act", text)
        block = fmt.section_block(text, "34-18-19")
        self.assertIn("## § 34-18-19 — Security deposits", block)
        self.assertIn("(a) A landlord may not demand or receive a security deposit, however denominated, in an amount", block)
        self.assertNotIn("History of Section", block)
        self.assertNotIn("P.L. 1986", block)
        self.assertNotIn("34-18-20", text)
        condo = (out / "title34/ch-34-36.1.md").read_text()
        self.assertIn("**Article IV Protection of Condominium Purchasers**", condo)
        self.assertIn("## § 34-36.1-4.08 — Purchaser’s rights to cancel", condo)
        self.assertIn("A purchaser may cancel within fifteen (15) days.", condo)
        citation = json.loads((out / "citations.json").read_text())["title34/ch-34-18.md#34-18-19"]
        self.assertEqual(citation["cite"], "R.I. Gen. Laws § 34-18-19")
        self.assertEqual(citation["url"], "https://webserver.rilegislature.gov/Statutes/TITLE34/34-18/34-18-19.htm")


if __name__ == "__main__":
    unittest.main()
