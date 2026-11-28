#!/usr/bin/python3
"""lawcorpus/usc_build.py and usc_index.py on tests/fixtures/usc (real sections cut from the OLRC release 119-142) and on a small hand-written XML for rare cases.

  python3 corpus/tests/test_corpus.py
"""
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
BUILD_USC = HERE.parent / "lawcorpus/usc_build.py"
BUILD_INDEX = HERE.parent / "lawcorpus/usc_index.py"
URL = "https://uscode.house.gov/us/usc/"

# Rare cases seen in the real release, made small: a footnote mark in a number, a section quoted inside another section, a section inside notes, a number used twice, and two numbers that differ only in case.
RARE = """<?xml version="1.0" encoding="UTF-8"?>
<uscDoc xmlns="http://xml.house.gov/schemas/uslm/1.0" identifier="/us/usc/t99"><meta><docPublicationName>Online@119-142</docPublicationName></meta><main>
<title identifier="/us/usc/t99"><num value="99">Title 99—</num><heading>TEST TITLE</heading>
<chapter identifier="/us/usc/t99/ch1"><num value="1">CHAPTER 1—</num><heading>FIRST</heading>
<section identifier="/us/usc/t99/s1"><num value="1">§ 1.<ref class="footnoteRef" idref="fn1">1</ref><note type="footnote"><num>1</num> So in original.</note></num><heading> Footnotes</heading>
<content><p>The rule applies<ref class="footnoteRef" idref="fn2">2</ref><note type="footnote">So in original.</note> to everyone.</p></content>
<notes type="uscNote"><note><p>Editorial words.</p><quotedContent><section identifier="/us/usc/t99/s50"><num value="50">“SEC. 50.</num><heading>Quoted in a note</heading></section></quotedContent></note></notes></section>
<section identifier="/us/usc/t99/s2"><num value="2">§ 2.</num><heading> Model agreement</heading><content><p>The agreement reads as follows:</p></content>
<section identifier="/us/usc/t99/s1"><num value="1">“SECTION 1.</num><heading> AGREEMENT.</heading><content>This agreement binds the parties.</content></section></section>
<section identifier="/us/usc/t99/s3"><num value="3">§ 3.</num><heading> First of two</heading><content>One.</content></section>
<section identifier="/us/usc/t99/s3"><num value="3">§ 3.</num><heading> Second of two</heading><content>Two.</content></section>
<section identifier="/us/usc/t99/s4a"><num value="4a">§ 4a.</num><heading> Small letter</heading><content>Small.</content></section>
<section identifier="/us/usc/t99/s4A"><num value="4A">§ 4A.</num><heading> Capital letter</heading><content>Capital.</content></section>
</chapter></title></main></uscDoc>
"""


def run(*args):
    return subprocess.run([sys.executable, *map(str, args)], capture_output=True, text=True)


class CorpusTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = Path(tempfile.mkdtemp(prefix="aijudge-corpus-"))
        cls.usc = cls.tmp / "corpus/us/usc"
        made = run(BUILD_USC, HERE / "fixtures/usc", cls.usc, "--min-sections", "0")
        assert made.returncode == 0, made.stderr
        # Twice, so swapping in a new INDEX over an old one is tested too.
        for _ in range(2):
            built = run(BUILD_INDEX, cls.tmp / "corpus")
            assert built.returncode == 0, built.stderr
        cls.citations = json.loads((cls.tmp / "corpus/citations.json").read_text())

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def text(self, rel):
        return (self.usc / rel).read_text(encoding="utf-8")

    def cite(self, rel):
        entry = self.citations["us/usc/" + rel]
        return entry["cite"], entry["url"]

    def test_each_section_has_its_own_file_named_after_its_number(self):
        files = sorted(p.relative_to(self.usc).as_posix() for p in self.usc.rglob("*.md"))
        self.assertEqual(len(files), 15)
        for rel in ("title-42/chapter-21/section-2000e-2.md", "title-26/chapter-1/section-1400Z-1.md", "title-26/no-chapter/section-9500.md",
                    "title-5/chapter-35/section-3598.md", "title-5/chapter-35/section-3598-dup2.md", "title-2/chapter-1/section-3-and-4.md", "title-2/chapter-3/section-44-to-46.md"):
            self.assertIn(rel, files)

    def test_citations(self):
        self.assertEqual(self.cite("title-42/chapter-21/section-2000e-2.md"), ("42 U.S.C. § 2000e–2", URL + "t42/s2000e-2/"))
        self.assertEqual(self.cite("title-26/chapter-1/section-1400Z-1.md"), ("26 U.S.C. § 1400Z–1", URL + "t26/s1400Z-1/"))
        self.assertEqual(self.cite("title-2/chapter-1/section-3-and-4.md"), ("2 U.S.C. §§ 3, 4", URL + "t2/s3/"))
        self.assertEqual(self.cite("title-2/chapter-3/section-44-to-46.md"), ("2 U.S.C. §§ 44 to 46", URL + "t2/s44/"))
        self.assertEqual(self.cite("title-5/chapter-35/section-3598-dup2.md")[0], "5 U.S.C. § 3598")

    def test_law_text_without_notes(self):
        title_vii = self.text("title-42/chapter-21/section-2000e-2.md")
        self.assertIn("\n# § 2000e–2. Unlawful employment practices\n", title_vii)
        self.assertIn("\n(a) Employer practices\nIt shall be an unlawful employment practice for an employer—\n  (1) to fail or refuse to hire", title_vii)
        civil_action = self.text("title-42/chapter-21/section-1983.md")
        self.assertIn("Every person who, under color of any statute", civil_action)
        self.assertIn("## Source Credit\n\n(R.S. § 1979;", civil_action)
        # The fixture keeps 1983's notes; none of them may reach the file.
        self.assertNotIn("Amendments", civil_action)
        self.assertNotIn("Editorial Notes", civil_action)
        footnotes = self.text("title-18/chapter-1/section-23.md")
        self.assertIn("\n# § 23. Court of the United States defined\n", footnotes)
        self.assertIn("expressly provided the term", footnotes)
        self.assertIn("See Federal Rules of Criminal Procedure", self.text("title-18/chapter-201/section-3003.md"))
        self.assertIn("\n| 1999 | $5,000,000. |\n", self.text("title-31/chapter-53/section-5355.md"))
        self.assertIn('section: "2000e–2"', title_vii)
        self.assertIn('subchapter_heading: "EQUAL EMPLOYMENT OPPORTUNITIES"', title_vii)

    def test_index_files(self):
        title42 = (self.tmp / "corpus/INDEX/title-42.md").read_text()
        self.assertIn("## Chapter 21 — CIVIL RIGHTS", title42)
        self.assertIn("### Subchapter VI — EQUAL EMPLOYMENT OPPORTUNITIES", title42)
        self.assertIn("§ 2000e–2 | Unlawful employment practices | us/usc/title-42/chapter-21/section-2000e-2.md", title42)
        # The Code's own order: 1983 (subchapter I) before 2000e (subchapter VI).
        self.assertLess(title42.index("§ 1983 |"), title42.index("§ 2000e |"))
        self.assertIn("## Not in a chapter", (self.tmp / "corpus/INDEX/title-26.md").read_text())
        titles = (self.tmp / "corpus/INDEX/titles.md").read_text()
        self.assertIn("- Title 42: The Public Health and Welfare — covers civil rights", titles)
        self.assertIn("current through PL 119-142", titles)
        build = json.loads((self.tmp / "corpus/INDEX/build.json").read_text())
        self.assertEqual((build["sections"], build["titles"], build["skipped_count"]), (15, 7, 0))
        self.assertFalse((self.tmp / "corpus/INDEX.new").exists() or (self.tmp / "corpus/INDEX.old").exists())

    def test_rare_cases(self):
        source = self.tmp / "rare"
        source.mkdir()
        (source / "usc99.xml").write_text(RARE, encoding="utf-8")
        out = self.tmp / "rare-out"
        made = run(BUILD_USC, source, out, "--min-sections", "0")
        self.assertEqual(made.returncode, 0, made.stderr)
        files = sorted(p.name for p in (out / "title-99/chapter-1").iterdir())
        # The quoted SECTION 1 and the section in the notes get no file; § 3 and § 4a/§ 4A each get two.
        self.assertEqual(files, ["section-1.md", "section-2.md", "section-3-dup2.md", "section-3.md", "section-4A-dup2.md", "section-4a.md"])
        first = (out / "title-99/chapter-1/section-1.md").read_text()
        self.assertIn("\n# § 1. Footnotes\n", first)
        self.assertIn("The rule applies to everyone.", first)
        self.assertNotIn("Editorial words", first)
        self.assertIn("This agreement binds the parties.", (out / "title-99/chapter-1/section-2.md").read_text())
        self.assertIn("Second of two", (out / "title-99/chapter-1/section-3-dup2.md").read_text())

    def test_a_short_release_is_refused(self):
        refused = run(BUILD_USC, HERE / "fixtures/usc", self.tmp / "short")
        self.assertNotEqual(refused.returncode, 0)
        self.assertIn("expected at least 50000", refused.stderr)


if __name__ == "__main__":
    unittest.main(verbosity=2)
