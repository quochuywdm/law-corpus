"""Builds a tiny Maryland Article file in the site's own HTML and checks sections, versions and citations."""
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from lawcorpus import fmt  # noqa: E402
from lawcorpus.states import md  # noqa: E402

PAGE = ('<html><div style="text-align: center;"><span style="font-weight: bold;">Article - Real Property</span></div><br><br>'
        '&sect;8&ndash;203.<br><br>&nbsp;&nbsp;&nbsp;&nbsp;(a)&nbsp;&nbsp;&nbsp;&nbsp;(1)&nbsp;&nbsp;&nbsp;&nbsp;In this section the following words have the meanings indicated.<br><br>'
        '&nbsp;&nbsp;&nbsp;&nbsp;(b)&nbsp;&nbsp;&nbsp;&nbsp;A landlord may not impose a security deposit in excess of the equivalent of 1 month&rsquo;s rent.<br><br>'
        '___________________________<br>(signature)<br><br>'
        '&sect;8&ndash;907.&nbsp;&nbsp;&nbsp;&nbsp;IN EFFECT<br><br>&nbsp;&nbsp;&nbsp;&nbsp;The old rule applies.<br><br>'
        '&sect;8&ndash;907.&nbsp;&nbsp;&nbsp;&nbsp;// EFFECTIVE JUNE 30, 2027 PER CHAPTERS 312 AND 313 OF 2024 //<br><br>&nbsp;&nbsp;&nbsp;&nbsp;The new rule applies.<br><br>'
        '&sect;8A&ndash;1806.<br><br>&nbsp;&nbsp;&nbsp;&nbsp;This subtitle may be cited as the Example Act.<br></html>\n')


class Maryland(unittest.TestCase):
    def test_article(self):
        tmp = Path(tempfile.mkdtemp())
        src, out = tmp / "src", tmp / "out"
        src.mkdir()
        (src / "grp.html").write_text(PAGE, encoding="utf-8")
        (src / "articles.json").write_text(json.dumps({"grp": "Real Property"}))
        manifest = md.build(src, out)
        self.assertEqual(manifest["sections"], 4)
        self.assertEqual(manifest["documents"], 2)
        text = (out / "grp/title-8.md").read_text()
        block = fmt.section_block(text, "8-203")
        self.assertIn("(a) (1) In this section", block)
        self.assertIn("1 month’s rent.", block)
        self.assertIn("___________________________ (signature)", block)
        self.assertNotIn("Article - Real Property", text)
        self.assertIn("## § 8-907 (2) — Effective June 30, 2027 Per Chapters 312 and 313 of 2024", text)
        self.assertIn("The new rule applies.", fmt.section_block(text, "8-907 (2)"))
        citations = json.loads((out / "citations.json").read_text())
        self.assertEqual(citations["grp/title-8.md#8-203"]["cite"], "Md. Code, Real Prop. § 8-203")
        self.assertEqual(citations["grp/title-8A.md#8A-1806"]["url"], "https://mgaleg.maryland.gov/mgawebsite/Laws/StatuteText?article=grp&section=8A-1806&enactments=false")


if __name__ == "__main__":
    unittest.main()
