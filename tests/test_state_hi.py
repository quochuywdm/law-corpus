"""Builds a tiny Hawaii chapter in the Legislature's Word-made page format and checks sections, history, notes, skips and citations."""
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from lawcorpus import fmt  # noqa: E402
from lawcorpus.states import hi  # noqa: E402

LINKS = "<div id='pageLinks'><div id='pageLinkLeft'><a href=\"../../Vol12/HRS0521/HRS_0521-0043.htm\">Previous</a></div></div></body></html>"


def word_page(paragraphs):
    return '﻿<html><body lang="EN-US"><div class="WordSection1">\n' + "\n".join(paragraphs) + "\n</div>\n" + LINKS


INDEX = word_page([
    '<p class="RegularParagraphs" align="center" style=\'text-align:center\'><b>CHAPTER\n521</b></p>',
    '<p class="RegularParagraphs" align="center" style=\'text-align:center\'><b>RESIDENTIAL\nLANDLORD-TENANT CODE</b></p>',
    '<p class="RegularParagraphs">    521-1 Short title</p>',
])
FIRST = word_page([
    '<p class="RegularParagraphs" align="center" style=\'text-align:center\'><b>PART I.  GENERAL PROVISIONS</b></p>',
    '<p class="RegularParagraphs" align="center" style=\'text-align:center\'><b>AND DEFINITIONS</b></p>',
    '<p class="RegularParagraphs">&nbsp;</p>',
    '<p class="XNotesHeading">Law Journals and Reviews</p>',
    '<p class="XNotes">  Risky Business. 24 UH L. Rev. 63 (2001).</p>',
    '<p class="RegularParagraphs">     <b>[</b><b>§521-1]  Short title.</b>  This chapter shall be known as the Residential Landlord-Tenant Code. [L 1972, c 132, pt of §1]</p>',
])
DEPOSITS = word_page([
    '<p class="RegularParagraphs">     <b> §521</b>-<b>44  Security deposits.</b>  (a)  As\nused in this section &quot;security deposit&quot; means money deposited by the tenant:</p>',
    '<p class="oneParagraph">     (1)  Remedy tenant defaults; and</p>',
    '<p class="RegularParagraphs">     (b)  The deposit shall not exceed one month\'s rent. [L 1972, c 132, pt of §1; am L 2015,\nc 29, §3]</p>',
    '<p class="RegularParagraphs">&nbsp;</p>',
    '<p class="XNotesHeading">Case Notes</p>',
    '<p class="XNotes">  Cited:  60 H. 52, 587 P.2d 807 (1978).</p>',
])
REPEALED = word_page(['<p class="RegularParagraphs">  <b>§521‑69.5  REPEALED.</b>  L 1991, c 212, §10.</p>'])


class Hawaii(unittest.TestCase):
    def test_chapter(self):
        tmp = Path(tempfile.mkdtemp())
        folder = tmp / "src" / "hrscurrent" / "Vol12_Ch0501-0588" / "HRS0521"
        folder.mkdir(parents=True)
        for name, page in [("HRS_0521-.htm", INDEX), ("HRS_0521-0001.htm", FIRST), ("HRS_0521-0044.htm", DEPOSITS), ("HRS_0521-0069_0005.htm", REPEALED)]:
            (folder / name).write_text(page, encoding="utf-8")
        manifest = hi.build(tmp / "src", tmp / "out")
        self.assertEqual(manifest["sections"], 2)
        text = (tmp / "out" / "ch-521.md").read_text()
        self.assertIn("# Hawaii Revised Statutes chapter 521. Residential Landlord-tenant Code", text)
        self.assertIn("**PART I. GENERAL PROVISIONS AND DEFINITIONS**", text)
        self.assertIn("## § 521-1 — Short title", text)
        self.assertIn("## § 521-44 — Security deposits", text)
        block = fmt.section_block(text, "521-44")
        self.assertIn('(a) As used in this section "security deposit" means', block)
        self.assertIn("one month's rent.", block)
        self.assertNotIn("[L 1972", text)
        self.assertNotIn("Cited", text)
        self.assertNotIn("Risky Business", text)
        self.assertNotIn("521-69.5", text)
        cite = json.loads((tmp / "out" / "citations.json").read_text())["ch-521.md#521-44"]
        self.assertEqual(cite["cite"], "Haw. Rev. Stat. § 521-44")
        self.assertEqual(cite["url"], "https://www.capitol.hawaii.gov/hrscurrent/Vol12_Ch0501-0588/HRS0521/HRS_0521-0044.htm")


if __name__ == "__main__":
    unittest.main()
