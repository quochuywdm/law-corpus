"""Builds a tiny Arizona title from an azleg.gov title page and section pages and checks chapters, articles, headings and citations."""
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from lawcorpus.states import az  # noqa: E402

LISTING = ('<h1 class="topTitle">Title 41 - State Government</h1>'
           '<div id="chapter9" class="accordion"><h5 style="height:2.2em"><a class="one-sixth first" href="">Chapter 9</a><div class="two-thirds">CIVIL RIGHTS</div></h5>'
           '<div class="article"><a class="one-sixth first" href="">Article 4</a><span class="five-sixths">Discrimination in Employment</span><div>'
           '<ul><li class="colleft"><a class="stat" href="/viewdocument/?docName=https://www.azleg.gov/ars/41/01463.htm">41-1463</a></li></ul>'
           '<ul><li class="colleft"><a class="stat" href="/viewdocument/?docName=https://www.azleg.gov/ars/41/01401.htm">41-1401</a></li></ul>'
           '<ul><li class="colleft"><a class="stat" href="/viewdocument/?docName=https://www.azleg.gov/ars/41/01499.htm">41-1499</a></li></ul></div></div></div>')
SECTION = ('<HTML><HEAD><TITLE>41-1463</TITLE></HEAD><BODY>\n<p><font color=GREEN>41-1463</font>. <font color=PURPLE><u>Discrimination; unlawful practices; definition</u></font></p>\n'
           "<p>B. It is an unlawful employment practice for an employer:</p>\n<p>1. To fail or refuse to hire any individual.</p></BODY></HTML>")
# Some pages put the period inside the number and never close the heading font.
OPEN_HEADING = '<BODY><p><font color=GREEN>41-1401.</font> <font color=PURPLE><u>Civil rights division; definition </p><p>A. The division is established.</p></BODY>'
EMPTY = "<BODY><p><font color=GREEN>41-1499</font>. <font color=PURPLE><u>Repealed</u></font></p></BODY>"


class Arizona(unittest.TestCase):
    def test_title(self):
        tmp = Path(tempfile.mkdtemp())
        src, out = tmp / "src", tmp / "out"
        (src / "ars/41").mkdir(parents=True)
        (src / "title-41.html").write_text(LISTING)
        (src / "ars/41/01463.htm").write_text(SECTION)
        (src / "ars/41/01401.htm").write_text(OPEN_HEADING)
        (src / "ars/41/01499.htm").write_text(EMPTY)
        manifest = az.build(src, out)
        self.assertEqual(manifest["sections"], 2)
        text = (out / "t41/ch-9.md").read_text()
        self.assertIn("# Arizona Revised Statutes Title 41, Chapter 9 (Civil Rights)", text)
        self.assertIn("**Article 4. Discrimination in Employment**", text)
        self.assertIn("## § 41-1463 — Discrimination; unlawful practices; definition", text)
        self.assertIn("## § 41-1401 — Civil rights division; definition", text)
        self.assertIn("1. To fail or refuse to hire any individual.", text)
        citation = json.loads((out / "citations.json").read_text())["t41/ch-9.md#41-1463"]
        self.assertEqual(citation, {"cite": "A.R.S. § 41-1463", "url": "https://www.azleg.gov/ars/41/01463.htm"})


if __name__ == "__main__":
    unittest.main()
