"""Builds tiny Illinois samples in both source formats (a website act page and repository files) and checks sections, notes and citations."""
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from lawcorpus import fmt  # noqa: E402
from lawcorpus.states import il  # noqa: E402

FONT = '<font size="2" face="Courier New">'


def run(content):
    return f"<code>{FONT}{content}</font></code>"


def table(inner):
    return f'<table align="center" border="0" cellspacing="0" cellpadding="0" width="500"><tr><td><div align="justify">{inner}</div></td></tr></table> <br>\n'


WEBSITE = (
    '<h2 b-0yw6sxot5c>FullText Illinois Notary Public Act.</h2><div class="billtext-host"><div class="billtext-scale">'
    + table(run("\n\t") + "<code>&nbsp;&nbsp;&nbsp;&nbsp;</code>" + run("(5 ILCS 312/Art. I heading)") + " <center>" + run("ARTICLE I ") + "</center>" + run("\n") + "<center>" + run("GENERAL PROVISIONS") + "</center>")
    + table("<p></p><code>&nbsp;&nbsp;&nbsp;&nbsp;</code>" + run("(5 ILCS 312/1-101)") + " " + run("(from Ch. 102, par. 201-101)") + "<br><code>&nbsp;&nbsp;&nbsp;&nbsp;</code>" + run("Sec. 1-101. ") + run("\n\t\t") + run("Short Title. ") + run("\n\t\t") + run("This Act may be cited as the\n") + run("Illinois Notary Public Act.") + "<br>" + run("(Source: P.A. 86-1475.)"))
    + table("<p></p><code>&nbsp;&nbsp;&nbsp;&nbsp;</code>" + run("(5 ILCS 312/1-102)") + "<br><code>&nbsp;&nbsp;&nbsp;&nbsp;</code>" + run("Sec. 1-102. ") + run("Purposes.") + "<br><code>&nbsp;&nbsp;&nbsp;&nbsp;</code>"
            + run("(1) to simplify, clarify, and modernize the law ") + '</div></td></tr><tr><td><table align="center" border="0" cellspacing="0" cellpadding="0" width="100%"><tr><td width="1">'
            + run("&nbsp;&nbsp;&nbsp;&nbsp;") + '</td><td><div align="justify">' + run("governing notaries public; and") + '</div></td></tr></table></td></tr><tr><td><div align="justify">' + run("(2) to promote the public interest."))
    + table("<p></p><code>&nbsp;&nbsp;&nbsp;&nbsp;</code>" + run("(5 ILCS 312/1-105)") + "<br><code>&nbsp;&nbsp;&nbsp;&nbsp;</code>" + run("Sec. 1-105. ") + run("(Repealed).") + "<br>" + run("(Source: P.A. 101-645. Repealed internally, eff. 7-1-21.)"))
    + table("<p></p><code>&nbsp;&nbsp;&nbsp;&nbsp;</code>" + run("(5 ILCS 312/8-104)") + "<br><code>&nbsp;&nbsp;&nbsp;&nbsp;</code>" + run("Sec. 8-104. ") + run("\n\t\t") + run("\n\t\t") + run("This Act takes effect July 1, 1986.") + "<br>" + run("(Source: P.A. 84-322.)"))
    + '</div></div></div></section></main><footer id="footer">This site is maintained for the Illinois General Assembly.</footer>'
)

REPOSITORY = (
    "<!-- ftp.ilga.gov ILCS 076507100 -->\n<!--DOC 076507100F-->\n"
    '<table align="left" width="600"><tr><td><div align="justify"><code>&nbsp;&nbsp;&nbsp;&nbsp;</code>' + run("(765 ILCS 710/)") + " " + run("(Security Deposit Return Act.)") + "<br>" + run("Source: P.A. 78-588.") + "</div></td></tr></table>\n"
    "<!--DOC 076507100K1-->\n"
    '<table align="left" width="600"><tr><td><div align="justify"><p></p><code>&nbsp;&nbsp;&nbsp;&nbsp;</code>' + run("(765 ILCS 710/1)") + " " + run("(from Ch. 80, par. 101)")
    + "<br><code>&nbsp;&nbsp;&nbsp;&nbsp;</code>" + run("Sec. 1. ") + run("Statement of damage. ") + "<br><code>&nbsp;&nbsp;&nbsp;&nbsp;</code>"
    + run("(a) A lessor may not withhold any part of that deposit\nunless the lessor has furnished an itemized statement of the damage.") + "<br>" + run("(Source: P.A. 103-224, eff. 1-1-24.)") + "</div></td></tr></table>\n"
)


class Illinois(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.src = self.tmp / "src"
        self.src.mkdir()
        self.out = self.tmp / "out"
        (self.src / "000503120.html").write_text(WEBSITE, encoding="utf-8")
        (self.src / "076507100.html").write_text(REPOSITORY, encoding="utf-8")
        self.manifest = il.build(self.src, self.out)
        self.citations = json.loads((self.out / "citations.json").read_text())

    def block(self, rel, sid):
        return fmt.section_block((self.out / rel).read_text(), sid)

    def test_sections_and_repealed(self):
        self.assertEqual(self.manifest["sections"], 4)
        self.assertNotIn("ch-5/act-312.md#1-105", self.citations)

    def test_website_page(self):
        text = (self.out / "ch-5/act-312.md").read_text()
        self.assertIn("# Illinois Notary Public Act (5 ILCS 312/)", text)
        self.assertIn("**ARTICLE I. GENERAL PROVISIONS**", text)
        self.assertIn("## § 1-101 — Short Title", text)
        self.assertIn("This Act may be cited as the Illinois Notary Public Act.", self.block("ch-5/act-312.md", "1-101"))
        self.assertIn("(1) to simplify, clarify, and modernize the law governing notaries public; and", self.block("ch-5/act-312.md", "1-102"))
        self.assertIn("## § 1-102 — Purposes", text)
        # An old section with no catchline keeps its sentence as text.
        self.assertIn("## § 8-104\n\nThis Act takes effect July 1, 1986.", text)
        self.assertNotIn("Source:", text)
        self.assertNotIn("from Ch.", text)
        self.assertNotIn("maintained for", text)

    def test_repository_files(self):
        block = self.block("ch-765/act-710.md", "1")
        self.assertIn("furnished an itemized statement of the damage", block)
        self.assertNotIn("Source", block)
        self.assertIn("# Security Deposit Return Act (765 ILCS 710/)", (self.out / "ch-765/act-710.md").read_text())
        cite = self.citations["ch-765/act-710.md#1"]
        self.assertEqual(cite["cite"], "765 ILCS 710/1")
        self.assertEqual(cite["url"], "https://ftp.ilga.gov/ILCS/Ch%200765/Act%200710/076507100K1.html")

    def test_manifest_and_robots(self):
        acts = il.parse_manifest("The following lists the order.\n\n000500000A\n076507100F\n076507100K0.01\n076507100K1\n")
        self.assertEqual(acts, {"076507100": ["076507100F", "076507100K0.01", "076507100K1"]})
        self.assertEqual(il.act_number("00055"), "5.5")
        self.assertEqual(il.document_url("000501000HArt. 1"), "https://ftp.ilga.gov/ILCS/Ch%200005/Act%200100/000501000HArt.%201.html")

        robots = b"User-agent: MJ12bot\nDisallow: /\n\nUser-agent: *\nDisallow: /search\n\nUser-agent: *\nCrawl-delay: 10\n"

        class Opener:
            def open(self, request, timeout):
                return io.BytesIO(robots)

        self.assertEqual(il.robots_rules(Opener(), il.WWW), (10.0, ["/search"]))

    def test_certificate_loads(self):
        # The embedded PEM must parse, or every request would fail on GitHub.
        self.assertIsNotNone(il.opener())


if __name__ == "__main__":
    unittest.main()
