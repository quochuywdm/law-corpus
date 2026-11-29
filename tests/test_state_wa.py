"""Builds a tiny RCW chapter in the app.leg.wa.gov full-chapter format and checks sections, a part heading, history left out, two versions of one section and citations."""
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from lawcorpus import fmt  # noqa: E402
from lawcorpus.states import wa  # noqa: E402


def block(sid, caption, paragraphs):
    body = "".join(f'<div style="text-indent:0.5in;">{p}</div>' for p in paragraphs)
    return (f"<a name='{sid}' ></a><div><h3><a class=\"btn\" href=\"x&amp;pdf=true\">PDF</a>RCW  <a href='http://app.leg.wa.gov/RCW/default.aspx?cite={sid}'>{sid}</a></h3></div>"
            f"<div><h3>{caption}</h3></div><div>{body}</div>"
            "<div style=\"margin-top:15pt;margin-bottom:0pt;\">[ <a href='x'>2020 c 52 s 1</a>.]</div>"
            "<div style=\"margin-top:0.25in;\"><h3>NOTES:</h3></div><div><div>Severability—1993 c 69: See note.</div></div>")


PART = "<a name='49.60.09999' ></a><div><div>ARTICLE 1</div><div>GENERAL PROVISIONS</div></div>"
PAGE = ("<html><body>" + PART + block("49.60.180", "Unfair practices of employers.", ["It is an unfair practice for any employer:", "(1) To refuse to hire any person because of age."])
        + block("49.60.230", "Complaint may be filed. <span style=\"font-style:italic;\">(Effective until July 1, 2027.)</span>", ["(1) Who may file a complaint."])
        + block("49.60.230", "Complaint may be filed. <span style=\"font-style:italic;\">(Effective July 1, 2027.)</span>", ["(1) Who may file a complaint, later version."])
        + "</body></html>")


class Washington(unittest.TestCase):
    def test_chapter(self):
        tmp = Path(tempfile.mkdtemp())
        src, out = tmp / "src", tmp / "out"
        src.mkdir()
        (src / "49.60.html").write_text(PAGE)
        (src / "chapters.json").write_text(json.dumps({"49.60": "Discrimination—Human rights commission"}))
        manifest = wa.build(src, out)
        self.assertEqual(manifest["sections"], 3)
        text = (out / "ch-49.60.md").read_text()
        self.assertIn("# RCW Chapter 49.60 (Discrimination—Human rights commission)", text)
        self.assertIn("## § 49.60.180 — Unfair practices of employers", text)
        self.assertIn("(1) To refuse to hire any person because of age.", text)
        self.assertNotIn("2020 c 52", text)
        self.assertIn("**Article 1. General Provisions**", text)
        self.assertNotIn("49.60.09999", text)
        self.assertNotIn("Severability", text)
        self.assertIn("## § 49.60.230 (2) — Complaint may be filed. (Effective July 1, 2027.)", text)
        citation = json.loads((out / "citations.json").read_text())["ch-49.60.md#49.60.180"]
        self.assertEqual(citation, {"cite": "RCW 49.60.180", "url": "https://app.leg.wa.gov/RCW/default.aspx?cite=49.60.180"})
        self.assertIn("It is an unfair practice", fmt.section_block(text, "49.60.180"))


if __name__ == "__main__":
    unittest.main()
