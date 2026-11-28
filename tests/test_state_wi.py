"""Builds a tiny Wisconsin viewer sample and checks sections, note removal, window merging and citations."""
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from lawcorpus import fmt  # noqa: E402
from lawcorpus.states import wi  # noqa: E402


def div(kind, path, inner, section=None):
    attribute = f' data-section="{section}"' if section else ""
    return f'<div class="{kind}" style="x" data-path="/statutes/statutes/704/{path}"{attribute} data-cites=\'[]\'>{inner}</div>'


WINDOW = ("<div id=\"document\" class=\"statutes\"><div class='navigation'><a href='/statutes/statutes/704/_1?up=1'>Up</a></div>"
          + div("qsnum_chap", "title", '<span class="qstr">CHAPTER 704</span>')
          + div("qstitle_chap", "_3", '<span style="font-weight: bold"><span class="qstr">LANDLORD AND TENANT</span></span>')
          + div("qstoc_entry", "_4", '<span class="qstr"><a rel="statutes/704.01" href="/document/statutes/704.01">704.01</a> Definitions.</span>')
          + div("qsnum_subchap", "_5", '<span class="qstr">SUBCHAPTER I</span>')
          + div("qstitle_subchap", "_6", '<span class="qstr">GENERAL PROVISIONS</span>')
          + div("qsatxt_1sect  level3", "01", '<a class="reference" href="/document/statutes/704.01">704.01</a><span class="qsnum_sect"><span class="qstr" >704.01</span></span>'
                '<span class="qstr" > </span><span class="qstitle_sect"><span class="qstr" >Definitions.</span></span><span class="qstr" >  </span>'
                '<span class="qstr">In this chapter, unless the context indicates otherwise:</span>', "704.01")
          + div("qsatxt_2subsect  level4", "01/2", '<a class="reference" href="/document/statutes/704.01(2)">704.01(2)</a><span class="qsnum_subsect"><span ><span class="qstr">(2)</span></span></span>'
                '<span class="qstr">  “Periodic tenant” means a tenant who holds possession without a valid lease.</span>', "704.01")
          + div("qsnote_history", "01/2/_1", '<span class="qstr"><span class="reference">704.01 History</span>History: 1983 a. 189.</span>', "704.01")
          + div("qsnote_annot", "01/2/_2", '<span class="qstr"><span class="reference">704.01 Annotation</span>A tenant at will is not a lessee. 1 Wis. 2d 1.</span>', "704.01")
          + "<div class='navigation'><a href='/statutes/statutes/704/01/2/_2?down=1'>Down</a></div>"
          + "<div class='navigation_down' style='display:none;'><a href='/scroll/down/60/statutes/statutes/704'>Down</a></div></div>")
NEXT = ("<div id=\"document\" class=\"statutes\">"
        + div("qsnote_annot", "01/2/_2", '<span class="qstr">A tenant at will is not a lessee.</span>', "704.01")
        + div("qsatxt_1sect  level3", "04", '<a class="reference" href="/document/statutes/704.04">704.04</a><span class="qsnum_sect"><span class="qstr" >704.04</span></span>'
              '<span class="qstitle_sect"><span class="qstr" >Repealed.</span></span>', "704.04")
        + div("qsatxt_1sect  level3", "07", '<a class="reference" href="/document/statutes/704.07">704.07</a><span class="qsnum_sect"><span class="qstr" >704.07</span></span>'
              '<span class="qstitle_sect"><span class="qstr" >Repairs; untenantability.</span></span><span class="qstr">  </span>', "704.07")
        + div("qsatxt_4subdiv  level6", "07/2/a/1", '<a class="reference" href="/document/statutes/704.07(2)(a)1.">704.07(2)(a)1.</a><span class="qsnum_subdiv"><span ><span class="qstr">1.</span></span></span>'
              '<span class="qstr">  Keep in a reasonable state of repair portions of the premises over which the landlord maintains control.</span>', "704.07")
        + "<div class='navigation'><a href='/statutes/statutes/704/07/2/a/1?down=1'>Down</a></div></div>")


class Wisconsin(unittest.TestCase):
    def test_windows(self):
        found = wi.nodes(WINDOW)
        self.assertEqual(found[0][0], "/statutes/statutes/704/title")
        self.assertEqual(found[-1][0], "/statutes/statutes/704/01/2/_2")
        self.assertEqual(wi.DOWN.search(WINDOW).group(1), "/statutes/statutes/704/01/2/_2?down=1")

    def test_chapter(self):
        tmp = Path(tempfile.mkdtemp())
        src, out = tmp / "src", tmp / "out"
        src.mkdir()
        blocks = {}
        for page in (WINDOW, NEXT):
            for path, chunk in wi.nodes(page):
                blocks.setdefault(path, chunk)
        (src / "704.html").write_text('<div id="document">\n' + "\n".join(blocks.values()) + "\n</div>\n", encoding="utf-8")
        manifest = wi.build(src, out)
        self.assertEqual(manifest["sections"], 2)
        text = (out / "ch-704.md").read_text()
        self.assertIn("# Wisconsin Statutes, Chapter 704. Landlord and Tenant", text)
        self.assertIn("**Subchapter I — General Provisions**", text)
        block = fmt.section_block(text, "704.01")
        self.assertIn("## § 704.01 — Definitions", block)
        self.assertIn("In this chapter, unless the context indicates otherwise:", block)
        self.assertIn("(2) “Periodic tenant” means a tenant who holds possession without a valid lease.", block)
        self.assertNotIn("History", text)
        self.assertNotIn("Wis. 2d", text)
        self.assertNotIn("704.04", text)
        self.assertEqual(text.count("## § 704.01"), 1)
        citations = json.loads((out / "citations.json").read_text())
        self.assertEqual(citations["ch-704.md#704.07"], {"cite": "Wis. Stat. § 704.07", "url": "https://docs.legis.wisconsin.gov/document/statutes/704.07"})
        self.assertEqual(fmt.check(out, wi.SAMPLES, 0), [])


if __name__ == "__main__":
    unittest.main()
