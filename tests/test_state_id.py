"""Builds a tiny Idaho chapter in pdftotext's output and checks sections, history removal, page numbers and citations."""
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from lawcorpus import fmt  # noqa: E402
from lawcorpus.states import id as idaho  # noqa: E402

RAW = """TITLE 6
ACTIONS IN PARTICULAR CASES
CHAPTER 3
FORCIBLE ENTRY AND UNLAWFUL DETAINER
6-301. FORCIBLE ENTRY DEFINED. Every person is guilty of a forcible entry who either:
1. By breaking open doors, windows or other parts of a house, enters upon or into any real
property; or,
2. Who, after entering peaceably upon real property, turns out, by
force, the party in possession.
[(6-301) C.C.P. 1881, sec. 795; R.S., R.C., & C.L., sec. 5091; C.S.,
sec. 7320; I.C.A., sec. 9-301.]
6-302. [REPEALED.]
6-310A. LIMITED ALTERNATIVE REMEDY TO REMOVE UNAUTHORIZED PERSONS FROM
RESIDENTIAL REAL PROPERTY. (1) A property owner may remove a person under
section

\f2
6-303, Idaho Code, within three
(3) days after notice.
[6-310A, added 2024, ch. 1, sec. 1, p. 2.]
6-318.
verified.

PLEADINGS MUST BE VERIFIED. The complaint and answer must be
[(6-318) C.C.P. 1881, sec. 812.]
PART 2.
SECURITY
6-321. SECURITY DEPOSITS. (1) The landlord shall not retain any part of a security deposit to cover normal wear and tear.
(2) Refunds shall be made within twenty-one
(21) days.
[6-321, added 1977, ch. 45, sec. 5, p. 83.]
"""


class Idaho(unittest.TestCase):
    def test_chapter(self):
        tmp = Path(tempfile.mkdtemp())
        src, out = tmp / "src", tmp / "out"
        src.mkdir()
        (src / "T6CH3.txt").write_text(RAW, encoding="utf-8")
        manifest = idaho.build(src, out)
        self.assertEqual(manifest["sections"], 4)
        text = (out / "title6/ch-3.md").read_text()
        self.assertIn("# Idaho Statutes Title 6, Chapter 3. Forcible Entry and Unlawful Detainer", text)
        self.assertIn("**Part 2. Security**", text)
        block = fmt.section_block(text, "6-301")
        self.assertIn("## § 6-301 — FORCIBLE ENTRY DEFINED", block)
        self.assertIn("1. By breaking open doors, windows or other parts of a house, enters upon or into any real property; or,", block)
        self.assertIn("2. Who, after entering peaceably upon real property, turns out, by force, the party in possession.", block)
        self.assertNotIn("C.C.P.", text)
        self.assertNotIn("added", text)
        self.assertNotIn("6-302", text)
        remedy = fmt.section_block(text, "6-310A")
        self.assertIn("## § 6-310A — LIMITED ALTERNATIVE REMEDY TO REMOVE UNAUTHORIZED PERSONS FROM RESIDENTIAL REAL PROPERTY", remedy)
        self.assertIn("under section 6-303, Idaho Code, within three (3) days after notice.", remedy)
        self.assertIn("The complaint and answer must be verified.", fmt.section_block(text, "6-318"))
        self.assertIn("(2) Refunds shall be made within twenty-one (21) days.", fmt.section_block(text, "6-321"))
        citations = json.loads((out / "citations.json").read_text())
        self.assertEqual(citations["title6/ch-3.md#6-321"], {"cite": "Idaho Code § 6-321", "url": "https://legislature.idaho.gov/statutesrules/idstat/Title6/T6CH3/SECT6-321/"})
        self.assertEqual(fmt.check(out, idaho.SAMPLES[:1], 0), [])


if __name__ == "__main__":
    unittest.main()
