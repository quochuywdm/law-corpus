"""Builds tiny UK and Canada sources and checks the shared format the AI Judge runner relies on."""
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from lawcorpus import ca, fmt, uk  # noqa: E402

FIXTURES = Path(__file__).resolve().parent / "fixtures"


class Build(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())

    def test_uk(self):
        manifest = uk.build(FIXTURES / "uk", self.tmp / "out")
        self.assertEqual(manifest["jurisdiction"], "uk")
        citations = json.loads((self.tmp / "out/citations.json").read_text())
        self.assertEqual(citations["ukpga/2099-1.md#2"], {"cite": "Example Act 2099, s. 2", "url": "https://www.legislation.gov.uk/ukpga/2099/1/section/2"})
        self.assertIn("ukpga/2099-1.md#Sch. 1 para. 1", citations)
        text = (self.tmp / "out/ukpga/2099-1.md").read_text()
        block = fmt.section_block(text, "2")
        self.assertIn("treats her unfavourably", block)
        self.assertNotIn("[^c1]", text)
        self.assertNotIn("Words substituted", text)
        self.assertNotIn("](https://", text)
        self.assertEqual(fmt.check(self.tmp / "out", [("Example Act 2099, s. 2", "unfavourably")], 2), [])

    def test_canada(self):
        manifest = ca.build(FIXTURES / "ca", self.tmp / "out")
        self.assertEqual(manifest["sections"], 2)
        citations = json.loads((self.tmp / "out/citations.json").read_text())
        self.assertEqual(citations["acts/X-1.md#2"]["url"], "https://laws-lois.justice.gc.ca/eng/acts/X-1/section-2.html")
        block = fmt.section_block((self.tmp / "out/acts/X-1.md").read_text(), "2")
        self.assertIn("medical leave", block)
        self.assertIn("(a) personal illness", block)
        self.assertNotIn("R.S.C.", block)

    def test_long_documents_split_between_sections(self):
        corpus = fmt.Corpus(self.tmp / "out", "test", "Test", "here")
        long_body = ["line"] * 900
        items = [fmt.Group("Part 1")] + [fmt.Section(str(n), "", long_body, f"T, s. {n}", "u") for n in range(1, 4)]
        corpus.add("t/doc", "Doc", {}, items)
        corpus.finish()
        files = sorted(p.name for p in (self.tmp / "out/t").iterdir())
        self.assertEqual(files, ["doc-p01.md", "doc-p02.md", "doc-p03.md"])
        for name in files:
            self.assertEqual((self.tmp / "out/t" / name).read_text().count(fmt.SECTION_MARK), 1)

    def test_names_claude_code_will_not_read_are_refused(self):
        corpus = fmt.Corpus(self.tmp / "out", "us-xx", "Example", "example")
        for stem in ("ch-159A1~2", "a:b", "ch-1...", "ch-1."):
            with self.assertRaises(ValueError):
                corpus.add(stem, "Example", {}, [])
        self.assertEqual(corpus.add("ch-159A1_2", "Example", {}, []), 0)

    def test_repeated_sids_get_a_suffix(self):
        items = [fmt.Section("5", "", ["a"], "c", "u"), fmt.Section("5", "", ["b"], "c", "u")]
        self.assertEqual([i.sid for i in fmt.unique_sids(items)], ["5", "5 (2)"])

    def test_check_reports_missing_and_wrong_sections(self):
        uk.build(FIXTURES / "uk", self.tmp / "out")
        problems = fmt.check(self.tmp / "out", [("Example Act 2099, s. 9", "x"), ("Example Act 2099, s. 2", "not in the text")], 100)
        self.assertEqual(len(problems), 3)


if __name__ == "__main__":
    unittest.main()
