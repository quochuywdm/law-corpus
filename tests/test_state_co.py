"""Builds a tiny Colorado title from the OLLS Word-made HTML and checks articles, parts, the skipped section list, notes left out and citations."""
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from lawcorpus.states import co  # noqa: E402

TITLE = """<html><head><title>Title 38 - Property - Real and Personal - Colorado Revised Statutes 2026</title></head><body>
<p class=MsoNormal align=center style='text-align:center'><b><span>TENANTS AND LANDLORDS</span></b></p>
<p class=MsoNormal align=center style='text-align:center;page-break-after:avoid'><b><span>ARTICLE 12</span></b></p>
<p class=MsoNormal align=center style='text-align:center;page-break-after:avoid'><b><span>Tenants and Landlords</span></b></p>
<p class=MsoNormal align=center style='text-align:center;page-break-after:avoid'><span>PART 1<br>
SECURITY DEPOSITS - WRONGFUL WITHHOLDING</span></p>
<p class=MsoNormal style='margin-left:1.25in;text-indent:-1.25in'><span>38-12-103.</span> <span>Return of security deposit.</span></p>
<p class=MsoNormal>&nbsp;</p>
<p class=MsoNormal style='text-indent:.15in;page-break-after:avoid'><b><span>38-12-103.</span></b><span>    <b>Return of security deposit.</b> </span></p>
<p class=MsoNormal style='text-align:justify'><span>(1) (a)    A landlord shall, within thirty days after the termination of a lease or
surrender of a premises, return the full security deposit.</span></p>
<p class=MsoNormal style='text-align:justify'><span>(b)    Except as provided in section 38-12-104, a landlord has actual cause to retain only for:</span></p>
<p class=MsoNormal style='text-align:justify'><b><span>Source:</span></b><span> L. 76: Entire part added, p. 731, &#167; 1.</span></p>
<p class=MsoNormal style='text-align:justify'><b><span>Cross references:</span></b><span> For the statute of limitations, see 13-80-103.</span></p>
<p class=MsoNormal style='text-indent:.15in;page-break-after:avoid'><b><span>38-12-105.</span></b><span>    <b>Repealed.</b></span></p>
<p class=MsoNormal style='text-indent:.15in'><b><span>Source:</span></b><span> L. 2001.</span></p>
<p class=MsoNormal align=center style='text-align:center'><b><span>ANNOTATION</span></b></p>
<p class=MsoNormal style='text-align:justify'><span>Law reviews. For an article, see 12 Colo. Law. 1 (1983).</span></p>
<p class=MsoNormal align=center style='text-align:center;page-break-after:avoid'><span>PART 2<br>
SECURITY DEPOSITS - EMPTY</span></p>
<p class=MsoNormal align=center style='text-align:center;page-break-after:avoid'><span>PART 3<br>
LEASES</span></p>
<p class=MsoNormal style='text-indent:.15in'><b><span>38-12-301. Short title.</span></b><span> This part may be cited as the Lease Act.</span></p>
</body></html>"""


class Colorado(unittest.TestCase):
    def test_title(self):
        tmp = Path(tempfile.mkdtemp())
        src, out = tmp / "src", tmp / "out"
        src.mkdir()
        (src / "crs2026-title-38.htm").write_bytes(TITLE.encode("cp1252"))
        manifest = co.build(src, out)
        self.assertEqual(manifest["sections"], 2)
        text = (out / "t38" / "art-12.md").read_text()
        self.assertIn("# Colorado Revised Statutes Title 38, Article 12 (Tenants and Landlords)", text)
        self.assertIn("**Part 1. Security Deposits - Wrongful Withholding**", text)
        self.assertNotIn("Part 2", text)
        self.assertIn("**Part 3. Leases**", text)
        self.assertIn("## § 38-12-103 — Return of security deposit\n\n(1) (a) A landlord shall, within thirty days after the termination of a lease or surrender of a premises, return the full security deposit.\n(b) Except as provided", text)
        self.assertIn("## § 38-12-301 — Short title\n\nThis part may be cited as the Lease Act.", text)
        for left_out in ("Source:", "Cross references", "Law reviews", "38-12-105"):
            self.assertNotIn(left_out, text)
        self.assertEqual(text.count("## § 38-12-103"), 1)
        citation = json.loads((out / "citations.json").read_text())["t38/art-12.md#38-12-103"]
        self.assertEqual(citation, {"cite": "Colo. Rev. Stat. § 38-12-103", "url": "https://olls.info/crs/crs2026-title-38.htm"})


if __name__ == "__main__":
    unittest.main()
