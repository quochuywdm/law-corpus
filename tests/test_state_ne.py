"""Builds a tiny Nebraska chapter page in the source format and checks sections, notes removal and citations."""
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from lawcorpus import fmt  # noqa: E402
from lawcorpus.states import ne  # noqa: E402

PAGE = """<html><body><div class="printwidth">
\t\t<strong>76-1416.
\t\t\tSecurity deposits; prepaid rent.</strong><br><p style="text-indent: 1.5em;">(1) A landlord may not demand or receive security in excess of one month's periodic rent.</p>
<p style="text-indent: 1.5em;">(2) The form reads:</p>
<p style="text-indent: 1.5em;"><table><tr><td>STATE OF NEBRASKA )</td><td></td></tr><tr><td>)</td><td> ss.</td></tr></table></p>
\t<div class="source">
<span><strong>Source:</strong></span><a href="/FloorDocs/83/PDF/Slip/LB293.pdf">Laws 1974, LB 293, &#167; 16; </a></div>
<br><div class="cross"><br><span><strong>Cross References</strong></span><ul><span>Nebraska Housing Agency Act, see section 71-1572.</span></ul></div>
<br><div class="anno"><span><strong>Annotations</strong></span><ul><div style="text-indent: 1em;">Hilliard v. Robertson, 253 Neb. 232 (1997).</div></ul></div>
</div>
 <br />
<div class="printwidth">
\t\t<strong>76-1417.
\t\t\tRepealed. Laws 1969, c. 614, &#167; 1.</strong><br></div>
 <br />
<div class="printwidth">
\t\t<strong>76-2,142.
\t\t\tTransferred to section <a href="/laws/statutes.php?statute=64-212">64-212</a>.</strong><br></div>
</body></html>"""


class Nebraska(unittest.TestCase):
    def test_chapter(self):
        tmp = Path(tempfile.mkdtemp())
        src, out = tmp / "src", tmp / "out"
        src.mkdir()
        # The real pages are UTF-8 with a stray Windows-1252 byte now and then.
        (src / "ch-76.html").write_bytes(PAGE.encode("utf-8").replace(b"The form reads", b"The FedNow\xae form reads"))
        (src / "chapters.tsv").write_text("76\tREAL PROPERTY\n")
        manifest = ne.build(src, out)
        self.assertEqual(manifest["sections"], 1)
        text = (out / "ch-76.md").read_text()
        self.assertIn("# Nebraska Revised Statutes Chapter 76. Real Property", text)
        block = fmt.section_block(text, "76-1416")
        self.assertIn("## § 76-1416 — Security deposits; prepaid rent", block)
        self.assertIn("in excess of one month's periodic rent", block)
        self.assertIn("STATE OF NEBRASKA )", block)
        self.assertIn("The FedNow® form reads:", block)
        self.assertNotIn("Laws 1974", block)
        self.assertNotIn("Cross References", text)
        self.assertNotIn("Hilliard", text)
        self.assertNotIn("76-1417", text)
        citation = json.loads((out / "citations.json").read_text())["ch-76.md#76-1416"]
        self.assertEqual(citation["cite"], "Neb. Rev. Stat. § 76-1416")
        self.assertEqual(citation["url"], "https://nebraskalegislature.gov/laws/statutes.php?statute=76-1416")


if __name__ == "__main__":
    unittest.main()
