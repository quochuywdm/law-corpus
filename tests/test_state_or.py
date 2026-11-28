"""Builds a tiny Oregon chapter page in its Word-made HTML and checks sections, history and note removal, repealed numbers and citations."""
import importlib
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from lawcorpus import fmt  # noqa: E402

# "or" is a Python keyword, so the module is loaded by name.
ors = importlib.import_module("lawcorpus.states.or")


def p(inner, centered=False):
    align = " align=center" if centered else ""
    return f"<p class=MsoNormal{align} style='margin-bottom:0in'><span style='font-family:\"Times New Roman\",serif'>{inner}</span></p>\r\n"


def b(inner, rest):
    return (f"<p class=MsoNormal style='margin-bottom:0in'><b><span style='font-family:\"Times New Roman\",serif'>\xa0\xa0\xa0\xa0\xa0 {inner}</span></b>"
            f"<span\r\nstyle='font-family:\"Times New Roman\",serif'>{rest}</span></p>\r\n")


PAGE = ("<html><body><div class=WordSection1>"
        + p("TITLE 51", True) + p("EMPLOYMENT", True)
        + p("Chapter     651.       Bureau of Labor") + p("                  659A.     Unlawful\r\nDiscrimination")
        + p("_______________", True)
        + p("Chapter\r\n90 — Residential Landlord and Tenant", True)
        + p("2025\r\nEDITION", True) + p("GENERAL PROVISIONS") + p("90.100       Definitions") + p("90.300       Security deposits")
        + p("GENERAL PROVISIONS")
        + b("90.100\r\nDefinitions.", " As\r\nused in this chapter:")
        + p("\xa0\xa0\xa0\xa0\xa0 (1) “Landlord” means the owner. [1973 c.559 §5; 2025 c.32 §85]")
        + b("Note:", " The amendments to 90.100 become operative January 2, 2028. The text that is operative is set forth for the user’s convenience.")
        + b("90.100.", " (1) “Landlord” means the owner or lessor.")
        + p("\xa0\xa0\xa0\xa0\xa0 (2) “Tenant” means a person.")
        + b("90.240", " [Formerly 91.740; renumbered 90.220 in 2005]")
        + p("FEES AND DEPOSITS")
        + "<p class=MsoNormal style='margin-bottom:0in'><span style='font-family:\"Times New Roman\",serif'>      <b>90.300\r\nSecurity deposits; </b><b>prepaid rent.</b> (1) A landlord may require a tenant to pay a security deposit.</span></p>\r\n"
        + p("THIS IS AN IMPORTANT NOTICE", True)
        + p("\xa0\xa0\xa0\xa0\xa0 (2) The landlord shall hold the deposit. [Formerly 91.760; 1993 c.369 §6]")
        + "</div></body></html>")


class Oregon(unittest.TestCase):
    def test_chapter(self):
        self.assertEqual(ors.listed_letters(PAGE), ["659A"])
        self.assertEqual(ors.file_name("659A"), "ors659A.html")
        tmp = Path(tempfile.mkdtemp())
        src, out = tmp / "src", tmp / "out"
        src.mkdir()
        (src / "ors090.html").write_bytes(PAGE.encode("cp1252"))
        manifest = ors.build(src, out)
        self.assertEqual(manifest["sections"], 2)
        text = (out / "ch-90.md").read_text()
        self.assertIn("# Oregon Revised Statutes, Chapter 90. Residential Landlord and Tenant", text)
        self.assertIn("**General Provisions**", text)
        self.assertIn("**Fees and Deposits**", text)
        self.assertEqual(text.count("**General Provisions**"), 1)
        first = fmt.section_block(text, "90.100")
        self.assertIn("As used in this chapter:", first)
        self.assertIn("(1) “Landlord” means the owner.", first)
        self.assertNotIn("1973 c.559", text)
        self.assertNotIn("Note:", text)
        self.assertNotIn("Tenant” means a person", text)
        self.assertNotIn("90.240", text)
        deposits = fmt.section_block(text, "90.300")
        self.assertIn("## § 90.300 — Security deposits; prepaid rent", deposits)
        self.assertIn("THIS IS AN IMPORTANT NOTICE", deposits)
        self.assertIn("(2) The landlord shall hold the deposit.", deposits)
        self.assertNotIn("Formerly", text)
        citations = json.loads((out / "citations.json").read_text())
        self.assertEqual(citations["ch-90.md#90.300"], {"cite": "Or. Rev. Stat. § 90.300", "url": "https://www.oregonlegislature.gov/bills_laws/ors/ors090.html"})
        self.assertEqual(fmt.check(out, ors.SAMPLES[:1], 0), [])


if __name__ == "__main__":
    unittest.main()
