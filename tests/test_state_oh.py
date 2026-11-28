"""Builds a tiny Ohio chapter page in the codes.ohio.gov format and checks sections, notes left out, citations and the robots.txt check."""
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from lawcorpus import fmt  # noqa: E402
from lawcorpus.states import oh  # noqa: E402

CELL = ('<tr><td class="name-cell"><div class="list-content"><span id="content-head-1" class="content-head">'
        '<span class="content-head-text">\n<a href="section-{sid}">Section {sid} <span class=\'codes-separator\'>|</span> {heading}</a>\n</span></span>'
        '<div id="content-body-1" class="content-body"><div class="laws-section-info"><div class="laws-section-info-module">'
        '<div class="label">Effective:</div><div class="value">October 3, 2023</div></div><div class="laws-section-info-module">'
        '<div class="label">Latest Legislation: </div><div class="value">House Bill 33 - 135th General Assembly</div></div></div>'
        '<section class="laws-body">\n<span>{body}</span>\n<div class="laws-notice"><p>Last updated August 17, 2023 at 12:35 PM</p></div>'
        '</section></div></div></td></tr>')
PAGE = ('<div class="laws-header"><h1>Chapter 5321 <span class=\'codes-separator\'>|</span> Landlords And Tenants</h1><div class="breadcrumbs">'
        '<div class="breadcrumbs-node"><a href="/ohio-revised-code">Ohio Revised Code</a></div>'
        '<div class="breadcrumbs-node"><a href="/ohio-revised-code/title-53">Title 53 Real Property</a></div></div></div>'
        '<table class="data-grid laws-table"><tr><th>Section</th></tr>'
        + CELL.format(sid="5321.16", heading="Procedures for security deposits.",
                      body="<p>(A) Any security deposit shall bear interest.</p><p> (B) The landlord shall act within thirty days after "
                           "termination of the rental agreement, under section <a class='section-link' href='/ohio-revised-code/section-5321.05'>5321.05</a>"
                           " of the Revised Code.</p>")
        + CELL.format(sid="5321.99", heading="[Repealed]", body="<p>Repealed by 132 v H 1, § 2.</p>")
        + "</table>")


class Ohio(unittest.TestCase):
    def test_chapter(self):
        tmp = Path(tempfile.mkdtemp())
        src, out = tmp / "src", tmp / "out"
        src.mkdir()
        (src / "chapter-5321.html").write_text(PAGE)
        manifest = oh.build(src, out)
        self.assertEqual(manifest["sections"], 1)
        text = (out / "ch-5321.md").read_text()
        self.assertIn("# Ohio Revised Code Title 53 Real Property, Chapter 5321: Landlords And Tenants", text)
        block = fmt.section_block(text, "5321.16")
        self.assertIn("## § 5321.16 — Procedures for security deposits", block)
        self.assertIn("(B) The landlord shall act within thirty days after termination of the rental agreement, under section 5321.05 of the Revised Code.", block)
        self.assertNotIn("Last updated", text)
        self.assertNotIn("House Bill 33", text)
        self.assertIsNone(fmt.section_block(text, "5321.99"))
        citation = json.loads((out / "citations.json").read_text())["ch-5321.md#5321.16"]
        self.assertEqual(citation["cite"], "Ohio Rev. Code § 5321.16")
        self.assertEqual(citation["url"], "https://codes.ohio.gov/ohio-revised-code/section-5321.16")

    def test_robots(self):
        self.assertTrue(oh.blocked("User-agent: * Disallow: /\n"))
        self.assertTrue(oh.blocked("User-agent: *\nDisallow: /\n"))
        self.assertFalse(oh.blocked("User-agent: *\nDisallow: /admin/\n"))
        self.assertFalse(oh.blocked("User-agent: *\nDisallow:\n"))


if __name__ == "__main__":
    unittest.main()
