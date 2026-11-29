"""Builds a tiny Massachusetts chapter from malegislature.gov API answers and checks paragraphs, repealed sections, links and citations."""
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from lawcorpus.states import ma  # noqa: E402

CHAPTER = {"Code": "151B", "Name": "UNLAWFUL DISCRIMINATION BECAUSE OF RACE", "IsRepealed": False, "Part": {"Code": "I"},
           "Sections": [{"Code": "4"}, {"Code": "4B"}, {"Code": "9"}]}
SECTION_4 = {"Code": "4", "Name": "Unlawful practices", "IsRepealed": False,
             "Text": "Section 4. It shall be an unlawful practice:  \r\n\r\n1. For an employer to refuse to hire.  \r\n\r\n1A. It shall be unlawful\r\nto impose terms."}
SECTION_4B = {"Code": "4B", "Name": "Repealed, 1990, 1", "IsRepealed": True, "Text": None}


class Massachusetts(unittest.TestCase):
    def test_chapter(self):
        tmp = Path(tempfile.mkdtemp())
        src, out = tmp / "src", tmp / "out"
        folder = src / "chapters" / "151B"
        folder.mkdir(parents=True)
        (folder / "chapter.json").write_text(json.dumps(CHAPTER))
        (folder / "4.json").write_text(json.dumps(SECTION_4))
        (folder / "4B.json").write_text(json.dumps(SECTION_4B))
        (src / "titles.json").write_text(json.dumps({"151B": "PartI/TitleXXI"}))
        manifest = ma.build(src, out)
        self.assertEqual(manifest["sections"], 1)
        text = (out / "ch-151B.md").read_text()
        self.assertIn("# Massachusetts General Laws Chapter 151B (Unlawful Discrimination Because of Race)", text)
        self.assertIn("## § 4 — Unlawful practices\n\nIt shall be an unlawful practice:\n1. For an employer to refuse to hire.\n1A. It shall be unlawful to impose terms.", text)
        self.assertNotIn("Section 4.", text)
        citation = json.loads((out / "citations.json").read_text())["ch-151B.md#4"]
        self.assertEqual(citation, {"cite": "Mass. Gen. Laws ch. 151B, § 4", "url": "https://malegislature.gov/Laws/GeneralLaws/PartI/TitleXXI/Chapter151B/Section4"})

    def test_title_regexes(self):
        page = """<a href="#titleXXI" onclick="accordionAjaxLoad('1', '21', 'XXI')">Title XXI</a>"""
        self.assertEqual(ma.ACCORDION.findall(page), [("1", "21", "XXI")])
        listing = '<ul class="generalLawsList"><li><a href="/Laws/GeneralLaws/PartI/TitleXXI/Chapter151B">Chapter 151B</a></li></ul>'
        self.assertEqual(ma.CHAPTER_LINK.findall(listing), [("PartI", "TitleXXI", "151B")])


if __name__ == "__main__":
    unittest.main()
