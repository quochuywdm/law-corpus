"""Builds tiny Louisiana samples (a saved table of contents and Law page fragments) and checks sections, history removal, files and citations."""
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from lawcorpus import fmt  # noqa: E402
from lawcorpus.states import la  # noqa: E402

TOC_PAGE = ('<span id="ctl00_ctl00_PageBody_PageContent_LabelHeader" style="font-size:Larger;font-weight:bold;">Revised Statutes - Title 9</span>'
            '<table><tr valign="top"> <td style="width:23%"> <a href="Law.aspx?d=106496" target="_blank">RS 9</a> </td>'
            '<td style="width:77%"> <a href="Law.aspx?d=106496" target="_blank">TITLE 9.CIVIL CODE-ANCILLARIES</a> </td> </tr>'
            '<tr  valign="top" style="background-color:#CCCCCC"> <td style="width:23%"> <a id="x1" href="Law.aspx?d=107468" target="_blank">RS 9:3251</a> </td>'
            '<td style="width:77%"> <a id="x2" href="Law.aspx?d=107468" target="_blank">Lessee\'s deposit to secure lease</a> </td> </tr>'
            '<tr valign="top"> <td> <a href="Law.aspx?d=107469" target="_blank">RS 9:3252</a> </td><td> <a href="Law.aspx?d=107469">Repealed by Acts 2001, No. 1, §1.</a> </td> </tr>'
            '<tr valign="top"> <td> <a href="Law.aspx?d=107470" target="_blank">RS 9:3258</a> </td><td> <a href="Law.aspx?d=107470">Notice</a> </td> </tr></table>')


def law_page(label, paragraphs):
    body = "".join(f"<p style=\"text-align:left\"><span style=\"font-family: 'Times New Roman', serif\">{p}</span></p>\n" for p in paragraphs)
    return (f'<span id="ctl00_PageBody_LabelName" class="title" style="font-size:Large;">{label}</span>&nbsp;\n'
            f'<span id="ctl00_PageBody_LabelDocument"><div id="WPMainDoc">\n{body}</div></span>')


class Louisiana(unittest.TestCase):
    def test_build(self):
        tmp = Path(tempfile.mkdtemp())
        src, out = tmp / "src", tmp / "out"
        rows = la.toc_rows(TOC_PAGE)
        self.assertEqual(la.folder_key("Revised Statutes - Title 9"), "rs-9")
        self.assertEqual(la.folder_key("Children\u2019s Code"), "chc")
        self.assertEqual([d for d, label, title in rows if la.wanted("rs-9", label, title)], ["107468", "107470"])
        (src / "rs-9").mkdir(parents=True)
        (src / "rs-9" / "toc.tsv").write_text("".join(f"{d}\t{label}\t{title}\n" for d, label, title in rows), encoding="utf-8")
        (src / "rs-9" / "107468.html").write_text(law_page("RS 9:3251", [
            "PART IV.&nbsp; LESSEE'S DEPOSIT",
            "&sect;3251.&nbsp; Lessee's deposit to secure lease; retention by lessor; conveyance of leased\npremises",
            "A.&nbsp; Any advance or deposit of money furnished by a tenant shall be returned to the tenant within one month after the lease shall terminate.",
            "NOTE: See Acts 2026, No. 63, §2 for effectiveness.",
            "Added by Acts 1972, No. 696, &sect;1.&nbsp; Amended by Acts 2026, No. 63, &sect;1."]), encoding="utf-8")
        (src / "rs-9" / "107470.html").write_text(law_page("RS 9:3258", [
            "CHAPTER 3-A.&nbsp; RESIDENTIAL LEASES",
            "&sect;3258.&nbsp; Notice",
            "The lessor shall give notice.",
            "Acts 1995, No. 1, &sect;1."]), encoding="utf-8")
        (src / "cc").mkdir()
        (src / "cc" / "toc.tsv").write_text("109729\tCC 2668\tContract of lease defined\n", encoding="utf-8")
        (src / "cc" / "109729.html").write_text(law_page("CC 2668", [
            "BOOK III.&nbsp; OF THE DIFFERENT MODES OF ACQUIRING THE OWNERSHIP OF THINGS",
            "TITLE IX. &nbsp;LEASE",
            "CHAPTER 1. &nbsp;GENERAL PROVISIONS",
            "Art. 2668. &nbsp;Contract of lease defined",
            "Lease is a synallagmatic contract by which one party, the lessor, binds himself to give the use of a thing.",
            "The consent of the parties is essential but not necessari&shy;ly sufficient.",
            "Acts 2004, No. 821, &#167;1, eff. Jan. 1, 2005.",
            "Revision Comments - 2004",
            "(a) This Article is new."]), encoding="utf-8")
        manifest = la.build(src, out)
        self.assertEqual(manifest["sections"], 3)
        first = (out / "rs-9/s-3251.md").read_text()
        self.assertIn("**Part IV. Lessee's Deposit**", first)
        self.assertIn("## § 9:3251 — Lessee's deposit to secure lease; retention by lessor; conveyance of leased premises", first)
        self.assertIn("within one month after the lease shall terminate", first)
        self.assertNotIn("Acts 1972", first)
        self.assertNotIn("NOTE:", first)
        self.assertNotIn("3252", first)
        chapter = (out / "rs-9/s-3258.md").read_text()
        self.assertIn("# Louisiana Revised Statutes Title 9, Chapter 3-A. Residential Leases", chapter)
        code = (out / "cc/art-2668.md").read_text()
        self.assertIn("# Louisiana Civil Code, Book III. Of the Different Modes of Acquiring the Ownership of Things, Title IX. Lease", code)
        self.assertIn("**Chapter 1. General Provisions**", code)
        self.assertIn("not necessarily sufficient", code)
        self.assertNotIn("Revision Comments", code)
        self.assertNotIn("This Article is new", code)
        citations = json.loads((out / "citations.json").read_text())
        self.assertEqual(citations["rs-9/s-3251.md#9:3251"], {"cite": "La. Rev. Stat. § 9:3251", "url": "https://legis.la.gov/legis/Law.aspx?d=107468"})
        self.assertEqual(citations["cc/art-2668.md#2668"]["cite"], "La. Civ. Code art. 2668")
        self.assertEqual(fmt.check(out, la.SAMPLES, 0), [])


if __name__ == "__main__":
    unittest.main()
