"""Builds a tiny Missouri "View entire chapter" sample and checks sections, history removal, versions and citations."""
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from lawcorpus import fmt  # noqa: E402
from lawcorpus.states import mo  # noqa: E402

PAGE = """<body lang="EN-US">
  <div class="norm" title="" style="background-color:#fffff7;">
    <p class="norm">
      <span class="bold">  535.300.<span>  </span>Security deposits, limitation — return of deposit, when.  — </span>1.  A landlord may not demand or receive a security deposit in excess of two months' rent.</p>
    <p class="norm">  2.  Within thirty days after the date of termination of the tenancy, the landlord shall:</p>
    <p class="norm">  (1)  Return the full amount of the security deposit; or</p>
    <p class="norm">  (2)  Furnish an itemized list.  <p class="tiny" style="font-size:4pt;margin:0px;">\xad\xad<p style="font-size:4pt;margin:0px;">\xad</p>The landlord shall have complied by mailing such statement.</p></p>
    <div class="foot" style="background-color:#fffade;">
      <p class="" title="Footnotes follow" style="font-size:small;color:red;margin:0px;">\xad\xad--------</p>
      <p class="norm">(L. 1983 H.B. 175 § 1, A.L. 2018 S.B. 581) </p>
      <p class="norm">(2007) Provision does not apply to tenants of commercial property.  PDQ Tower Services, Inc. v. Adams, 213 S.W.3d 697.</p>
    </div>
  </div>
  <p style="margin:0em 0em .5em 2em;"> ----------------- 535.300 8/28/2018 ----------------- </p>
  <div class="norm" title="">
    <p class="norm">
      <span class="bold">  535.310.<span>  </span>Repealed.  — </span></p>
  </div>
  <p style="margin:0em 0em .5em 2em;"> ----------------- 535.310 8/28/1997 ----------------- </p>
  <div class="norm" title="">
    <p class="norm">
      <span class="bold">  535.320.<span>  </span>Notice to quit.  — </span>Ten days' notice is required.</p>
  </div>
  <p style="margin:0em 0em .5em 2em;"> ----------------- 535.320 8/28/2014 ----------------- </p>
  <div class="norm" title="">
    <p class="norm">
      <span class="bold">  535.320.<span>  </span>Notice to quit.  — </span>Fourteen days' notice is required.</p>
  </div>
  <p style="margin:0em 0em .5em 2em;"> ----------------- 535.320 1/1/2027 ----------------- </p>
</body>"""


class Missouri(unittest.TestCase):
    def test_chapter(self):
        tmp = Path(tempfile.mkdtemp())
        src, out = tmp / "src", tmp / "out"
        src.mkdir()
        (src / "535.html").write_text(PAGE, encoding="utf-8")
        (src / "chapters.tsv").write_text("535\tLandlord-Tenant Actions\tXXXVI STATUTORY ACTIONS AND TORTS\n", encoding="utf-8")
        manifest = mo.build(src, out)
        self.assertEqual(manifest["sections"], 3)
        text = (out / "ch-535.md").read_text()
        self.assertIn("Revised Statutes of Missouri, Chapter 535. Landlord-Tenant Actions", text)
        block = fmt.section_block(text, "535.300")
        self.assertIn("## § 535.300 — Security deposits, limitation — return of deposit, when", block)
        self.assertIn("1. A landlord may not demand", block)
        self.assertIn("The landlord shall have complied by mailing such statement.", block)
        self.assertNotIn("H.B. 175", text)
        self.assertNotIn("S.W.3d", text)
        self.assertNotIn("535.310", text)
        self.assertIn("Notice to quit (version effective 1/1/2027)", text)
        citations = json.loads((out / "citations.json").read_text())
        self.assertEqual(citations["ch-535.md#535.300"], {"cite": "Mo. Rev. Stat. § 535.300", "url": "https://revisor.mo.gov/main/OneSection.aspx?section=535.300"})
        self.assertEqual(fmt.check(out, mo.SAMPLES[:1], 0), [])

    def test_home_chapters(self):
        home = ('<details style="x"><summary>a</summary><a href="/main/Home.aspx">Home</a></details>'
                '<details style="padding:0em"><summary><span class="lr-font-emph"> Chs. 441‑448  </span>'
                '<span class="lr-font-emph">XXIX OWNERSHIP AND CONVEYANCE OF PROPERTY</span></summary>'
                '<div><a class="lr-font-emph" href="/main/OneChapter.aspx?chapter=441" style="x">  441 Landlord and Tenant</a></div></details>')
        self.assertEqual(mo.chapters(home), [("441", "Landlord and Tenant", "XXIX OWNERSHIP AND CONVEYANCE OF PROPERTY")])


if __name__ == "__main__":
    unittest.main()
