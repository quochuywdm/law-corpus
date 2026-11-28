"""Builds a tiny Vermont full-chapter page and checks sections, history removal, skipped numbers and citations."""
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from lawcorpus import fmt  # noqa: E402
from lawcorpus.states import vt  # noqa: E402

PAGE = ('<div class="main" id="main-content"><div class="alert alert-warning"><p>NOTE: The Vermont Statutes Online is an unofficial copy.</p></div>'
        '<h2 class="statute-title"><a href="/statutes/title/09">Title <span class="dirty">9</span>: <span class="caps"> Commerce and Trade</span></a></h2>'
        '<h3 class="statute-chapter"><a href="/statutes/chapter/09/137">Chapter  <span class="dirty">137</span>: <span class="caps"> Residential Rental Agreements</span></a></h3>'
        '<ul class="item-list statutes-detail">\n</ul>\n<br>\n<ul class="item-list statutes-list">\n'
        '<li>\n<i><strong>Subchapter <span class="dirty">002</span>: <span class="caps">Residential Rental Agreements</span></strong></i>\n</li>\n'
        '<li><p></p><div>\n<p style="margin-left:0px"><b>§ 4461. Security deposits</b></p>\n'
        '<p style="text-indent:19.2px">(a) A security deposit is any advance, deposit, or prepaid rent, however named, which\n   is refundable to the tenant.\n</p>\n'
        '<p style="text-indent:19.2px">(b) The landlord may retain all or a portion of the deposit under subsection (a). (Added 1985, No. 175 (Adj. Sess.), § 1; amended 2007, No. 176 (Adj. Sess.), § 45.)\n</p>\n'
        "</div></li>\n"
        '<li><p></p><div>\n<p style="margin-left:0px"><b>§ 4466. Repealed. 1987, No. 74, § 2(b).</b></p>\n</div></li>\n'
        '<li><p></p><div>\n<p style="margin-left:0px"><b>§ 4468a. Age-restricted housing; notice</b></p>\n'
        '<p style="text-indent:19.2px">A landlord shall give notice of a rent increase under section 4455 of this title.</p>\n'
        '<p style="text-indent:19.2px">(Added 2023, No. 181 (Adj. Sess.), § 110, eff. June 17, 2024.)</p>\n'
        "</div></li>\n</ul>\n</div>\n"
        '<div class="sidebar"><ul class="subnav"><li><p>Vermont Statutes Online</p></li></ul></div>')


class Vermont(unittest.TestCase):
    def test_chapter(self):
        tmp = Path(tempfile.mkdtemp())
        (tmp / "src").mkdir()
        (tmp / "src" / "09-137.html").write_text(PAGE, encoding="utf-8")
        manifest = vt.build(tmp / "src", tmp / "out")
        self.assertEqual(manifest["sections"], 2)
        text = (tmp / "out" / "title9" / "ch-137.md").read_text()
        self.assertIn("# Vermont Statutes Title 9 (Commerce and Trade), Chapter 137. Residential Rental Agreements", text)
        self.assertIn("**Subchapter 2: Residential Rental Agreements**", text)
        block = fmt.section_block(text, "4461")
        self.assertIn("however named, which is refundable to the tenant.", block)
        self.assertIn("portion of the deposit under subsection (a).", block)
        self.assertNotIn("Added 1985", block)
        self.assertNotIn("4466", text)
        notice = fmt.section_block(text, "4468a")
        self.assertIn("under section 4455 of this title.", notice)
        self.assertNotIn("Added 2023", notice)
        self.assertNotIn("unofficial copy", text)
        citations = json.loads((tmp / "out" / "citations.json").read_text())
        self.assertEqual(citations["title9/ch-137.md#4461"]["cite"], "9 V.S.A. § 4461")
        self.assertEqual(citations["title9/ch-137.md#4461"]["url"], "https://legislature.vermont.gov/statutes/section/09/137/04461")


if __name__ == "__main__":
    unittest.main()
