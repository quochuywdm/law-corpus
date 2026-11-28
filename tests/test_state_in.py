"""Builds a tiny Indiana title file, zipped like the bulk download, and checks articles, history removal, versions and citations."""
import importlib
import json
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from lawcorpus import fmt  # noqa: E402

# "in" is a Python keyword, so the module is imported by name.
indiana = importlib.import_module("lawcorpus.states.in")

PAGE = ('<html><body><div class="title" id="35"><span id="ic_number">IC 35</span><span id="shortdescription">TITLE 35. CRIMINAL LAW AND PROCEDURE</span></div>'
        '<div class="article" id="35-42"><span id="ic_number">IC 35-42</span><span id="shortdescription">ARTICLE 42. OFFENSES AGAINST THE PERSON</span></div>'
        '<div class="chapter" id="35-42-1"><span id="ic_number">IC 35-42-1</span><span id="shortdescription">Chapter 1. Homicide</span></div>'
        '<div class="section" id="35-42-1-1"><span id="ic_number">IC 35-42-1-1</span><span id="shortdescription">Murder</span></div>'
        '<p>     Sec. 1. A person who:</p><p>(1) knowingly or intentionally kills another human being;</p><p>commits murder, a felony.</p>'
        '<p><i>As added by Acts 1976, P.L.148, SEC.2. Amended by P.L.158-2013, SEC.438.</i></p>'
        '<div class="section" id="35-42-1-2"><span id="ic_number">IC 35-42-1-2</span><span id="shortdescription">Repealed</span></div>'
        '<p>(Repealed by P.L.1-1990, SEC.1.)</p>'
        '<div class="chapter" id="35-42-2"><span id="ic_number">IC 35-42-2</span><span id="shortdescription">Chapter 2. Battery</span></div>'
        '<div class="section" id="35-42-2-1-a"><span id="ic_number">IC 35-42-2-1</span><span id="shortdescription">Battery</span></div>'
        '<p>Note: This version of section effective until 7-1-2027.</p><p>Sec. 1. Old battery rule.</p>'
        '<div class="section" id="35-42-2-1-b"><span id="ic_number">IC 35-42-2-1</span><span id="shortdescription">Battery</span></div>'
        '<p>Sec. 1. New battery rule.</p><p>As added by P.L.1-2026, SEC.1.</p>'
        '<div class="chapter" id="35-42-3"><span id="ic_number">IC 35-42-3</span><span id="shortdescription">Chapter 3. Repealed</span></div>'
        '</body></html>')


class Indiana(unittest.TestCase):
    def test_title(self):
        tmp = Path(tempfile.mkdtemp())
        src, out = tmp / "src", tmp / "out"
        src.mkdir()
        with zipfile.ZipFile(src / "2026-Indiana-Code-html.zip", "w") as archive:
            archive.writestr("2026_Indiana_Code_HTML/35.html", PAGE)
        manifest = indiana.build(src, out)
        self.assertEqual(manifest["sections"], 3)
        text = (out / "title-35/art-42.md").read_text()
        self.assertIn("# Indiana Code Title 35 (Criminal Law and Procedure), Article 42. Offenses Against the Person", text)
        self.assertIn("**Chapter 1. Homicide**", text)
        self.assertNotIn("Chapter 3", text)
        block = fmt.section_block(text, "35-42-1-1")
        self.assertIn("A person who:", block)
        self.assertNotIn("Sec. 1.", block)
        self.assertNotIn("As added by", block)
        self.assertIn("## § 35-42-2-1 (2) — Battery (version b)", text)
        self.assertNotIn("Note:", text)
        citations = json.loads((out / "citations.json").read_text())
        self.assertEqual(citations["title-35/art-42.md#35-42-1-1"]["cite"], "Ind. Code § 35-42-1-1")
        self.assertEqual(citations["title-35/art-42.md#35-42-1-1"]["url"], "https://iga.in.gov/laws/2026/ic/titles/35#35-42-1-1")
        self.assertEqual(fmt.check(out, indiana.SAMPLES, 1), [])


if __name__ == "__main__":
    unittest.main()
