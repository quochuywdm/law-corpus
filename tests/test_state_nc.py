"""Builds a tiny North Carolina chapter page and checks sections, history removal, skipped numbers and citations."""
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from lawcorpus import fmt  # noqa: E402
from lawcorpus.states import nc  # noqa: E402

PAGE = ('<html><head><style type="text/css">.cs2E44D3A6{text-align:center;text-indent:0pt;}'
        ".cs72F7C9C5{color:#000000;font-weight:bold;}.cs9D249CCB{color:#000000;font-weight:normal;}.cs4817DA29{text-align:justify;}</style></head><body>"
        '<h3 class="cs2E44D3A6"><span class="cs72F7C9C5">Chapter 42.</span></h3><h3 class="cs2E44D3A6"><span class="cs72F7C9C5">Landlord and Tenant.</span></h3>'
        '<p class="cs2E44D3A6"><span class="cs9D249CCB">Article 6.</span></p><p class="cs2E44D3A6"><span class="cs9D249CCB">Tenant Security Deposit Act.</span></p>'
        '<p class="cs4817DA29"><span class="cs72F7C9C5">&sect; 42-50. &nbsp;Deposits from the tenant.</span></p>'
        '<p class="cs4817DA29"><span class="cs9D249CCB">Security deposits shall be deposited in a trust account. (1977, c. 914, s. 1; 2015-93, s. 2; 2017-25, s. 2(a).)</span></p>'
        '<p class="cs4817DA29"><span class="cs9D249CCB">&nbsp;</span></p>'
        '<p class="cs4817DA29"><span class="cs72F7C9C5">&sect; 42-53.1. &nbsp;Pet fees.</span></p>'
        '<p class="cs4817DA29"><span class="cs9D249CCB">(a) A landlord may charge a fee permitted by G.S. 42-46(a).</span></p>'
        '<p class="cs4817DA29"><span class="cs9D249CCB">&sect; 42-46 applies to the fee.</span></p>'
        '<p class="cs4817DA29"><span class="cs9D249CCB">(b) The fee is not a deposit. (1977, c. 914, s. 1.)</span></p>'
        '<p class="cs4817DA29"><span class="cs72F7C9C5">&sect; 42-54: Repealed by Session Laws 1971, c. &nbsp;533, s. 11.</span></p>'
        '<p class="cs4817DA29"><a name="GSDocumentHeader"></a><span class="cs72F7C9C5">&sect;&sect; 42-55 through 42-56: &nbsp;Reserved for future codification purposes.</span></p>'
        "</body></html>")


class NorthCarolina(unittest.TestCase):
    def test_chapter(self):
        tmp = Path(tempfile.mkdtemp())
        (tmp / "src").mkdir()
        (tmp / "src" / "Chapter_42.html").write_text(PAGE, encoding="utf-8")
        manifest = nc.build(tmp / "src", tmp / "out")
        self.assertEqual(manifest["sections"], 2)
        text = (tmp / "out" / "ch-42.md").read_text()
        self.assertIn("# North Carolina General Statutes Chapter 42 (Landlord and Tenant)", text)
        self.assertIn("**Article 6. Tenant Security Deposit Act**", text)
        block = fmt.section_block(text, "42-50")
        self.assertIn("deposited in a trust account.", block)
        self.assertNotIn("1977", block)
        pets = fmt.section_block(text, "42-53.1")
        self.assertIn("permitted by G.S. 42-46(a).", pets)
        self.assertIn("§ 42-46 applies to the fee.", pets)
        self.assertIn("(b) The fee is not a deposit.", pets)
        self.assertNotIn("c. 914", pets)
        self.assertNotIn("42-54", text)
        self.assertNotIn("Reserved", text)
        citations = json.loads((tmp / "out" / "citations.json").read_text())
        self.assertEqual(citations["ch-42.md#42-50"]["cite"], "N.C. Gen. Stat. § 42-50")
        self.assertEqual(citations["ch-42.md#42-50"]["url"], "https://www.ncleg.gov/EnactedLegislation/Statutes/HTML/BySection/Chapter_42/GS_42-50.html")


if __name__ == "__main__":
    unittest.main()
