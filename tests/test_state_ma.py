"""Builds a tiny Massachusetts chapter from malegislature.gov API answers and checks paragraphs, repealed sections, links and citations."""
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from lawcorpus.states import ma  # noqa: E402

CHAPTER = {"Code": "151B", "Name": "UNLAWFUL DISCRIMINATION BECAUSE OF RACE", "IsRepealed": False, "Part": {"Code": "I"},
           "Sections": [{"Code": "4"}, {"Code": "4B"}, {"Code": "4C 1/2"}, {"Code": "9"}]}
SECTION_4 = {"Code": "4", "Name": "Unlawful practices", "IsRepealed": False,
             "Text": "Section 4. It shall be an unlawful practice:  \r\n\r\n1. For an employer to refuse to hire.  \r\n\r\n1A. It shall be unlawful\r\nto impose terms."}
SECTION_4B = {"Code": "4B", "Name": "Repealed, 1990, 1", "IsRepealed": True, "Text": None}
SECTION_4C_HALF = {"Code": "4C 1/2", "Name": "Half section", "IsRepealed": False, "Text": "Section 4C 1/2. A half section has its own text."}


class Massachusetts(unittest.TestCase):
    def test_chapter(self):
        tmp = Path(tempfile.mkdtemp())
        src, out = tmp / "src", tmp / "out"
        folder = src / "chapters" / "151B"
        folder.mkdir(parents=True)
        (folder / "chapter.json").write_text(json.dumps(CHAPTER))
        (folder / "4.json").write_text(json.dumps(SECTION_4))
        (folder / "4B.json").write_text(json.dumps(SECTION_4B))
        (folder / ma.file_name("4C 1/2")).write_text(json.dumps(SECTION_4C_HALF))
        (src / ma.TITLES).write_text(json.dumps({"151B": "PartI/TitleXXI", "159A1/2": "PartI/TitleXXII"}))
        half_chapter = src / "chapters" / ma.folder_name("159A1/2")
        half_chapter.mkdir(parents=True)
        (half_chapter / "chapter.json").write_text(json.dumps({"Code": "159A1/2", "Name": "TRANSPORTATION NETWORK COMPANIES", "IsRepealed": False, "Part": {"Code": "I"}, "Sections": [{"Code": "1"}]}))
        (half_chapter / "1.json").write_text(json.dumps({"Code": "1", "Name": "Definitions", "IsRepealed": False, "Text": "Section 1. As used in this chapter."}))
        manifest = ma.build(src, out)
        self.assertEqual(manifest["sections"], 3)
        text = (out / "ch-151B.md").read_text()
        self.assertIn("# Massachusetts General Laws Chapter 151B (Unlawful Discrimination Because of Race)", text)
        self.assertIn("## § 4 — Unlawful practices\n\nIt shall be an unlawful practice:\n1. For an employer to refuse to hire.\n1A. It shall be unlawful to impose terms.", text)
        self.assertNotIn("Section 4.", text)
        citation = json.loads((out / "citations.json").read_text())["ch-151B.md#4"]
        self.assertEqual(citation, {"cite": "Mass. Gen. Laws ch. 151B, § 4", "url": "https://malegislature.gov/Laws/GeneralLaws/PartI/TitleXXI/Chapter151B/Section4"})
        self.assertIn("## § 4C 1/2 — Half section\n\nA half section has its own text.", text)
        half = json.loads((out / "citations.json").read_text())["ch-151B.md#4C 1/2"]
        self.assertEqual(half["url"], "https://malegislature.gov/Laws/GeneralLaws/PartI/TitleXXI/Chapter151B/Section4C%201~2")
        citations = json.loads((out / "citations.json").read_text())
        tnc = [value for key, value in citations.items() if key.endswith("#1") and "159A" in key]
        self.assertIn("ch-159A1_2.md#1", citations)
        self.assertEqual([p.name for p in out.rglob("*~*")], [])
        self.assertEqual(tnc, [{"cite": "Mass. Gen. Laws ch. 159A1/2, \u00a7 1", "url": "https://malegislature.gov/Laws/GeneralLaws/PartI/TitleXXII/Chapter159A1~2/Section1"}])

    def test_half_section_codes(self):
        self.assertEqual(ma.url_code("13B1/2"), "13B1~2")
        self.assertEqual(ma.url_code("38A1/2 to 38P"), "38A1~2%20to%2038P")
        self.assertEqual(ma.url_code("6, 6A"), "6%2C%206A")
        self.assertEqual(ma.file_name("13B1/2"), "13B1~2.json")

    def test_title_regexes(self):
        page = """<a href="#titleXXI" onclick="accordionAjaxLoad('1', '21', 'XXI')">Title XXI</a>"""
        self.assertEqual(ma.ACCORDION.findall(page), [("1", "21", "XXI")])
        listing = '<ul class="generalLawsList"><li><a href="/Laws/GeneralLaws/PartI/TitleXXI/Chapter151B">Chapter 151B</a></li></ul>'
        self.assertEqual(ma.CHAPTER_LINK.findall(listing), [("PartI", "TitleXXI", "151B")])
        self.assertEqual(ma.CHAPTER_LINK.findall('<a href="/Laws/GeneralLaws/PartI/TitleXXII/Chapter159A1~2">'), [("PartI", "TitleXXII", "159A1~2")])


if __name__ == "__main__":
    unittest.main()
