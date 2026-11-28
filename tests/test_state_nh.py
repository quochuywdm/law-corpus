"""Builds a tiny New Hampshire merged chapter page and checks sections, history removal, skipped numbers and citations."""
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from lawcorpus import fmt  # noqa: E402
from lawcorpus.states import nh  # noqa: E402

PAGE = ("<html>\n<head>\n<title>Chapter 540-A PROHIBITED PRACTICES AND SECURITY DEPOSITS</title>\n</head>\n<body>\n"
        "<center><h1>TITLE LV<br>PROCEEDINGS IN SPECIAL CASES</h1></center>\n"
        "<center><h2>Chapter 540-A<br>PROHIBITED PRACTICES AND SECURITY DEPOSITS</h2></center>\n"
        "<center><h2>Security Deposits</h2></center>\n"
        "<center><h3>Section 540-A:6</h3></center>\n&nbsp;&nbsp;&nbsp;<b> 540-A:6 Procedure. &#150;</b>\n<codesect>\n<br>\n"
        "I. (a) A landlord shall not demand or receive any security deposit in excess of one month's rent.\n<br>\n"
        "(b) A landlord shall deliver a signed receipt.\n</codesect>\n"
        "<sourcenote>\n<p><b>Source.</b> 1985, 100:6, eff. July 9, 1985.\n</p>\n</sourcenote>\n"
        "<center><h3>Section 540-A:6-a</h3></center>\n&nbsp;&nbsp;&nbsp;<b> 540-A:6-a Repealed by 1990, 1:2, eff. Jan. 1, 1991. &#150;</b>\n"
        "<codesect>\n\n</codesect>\n<sourcenote>\n</sourcenote>\n"
        "<center><h3>Section 540-A:7</h3></center>\n&nbsp;&nbsp;&nbsp;<b> 540-A:7 Return of Security Deposit. &#150;</b>\n<codesect>\n"
        "A landlord shall return a security deposit to a tenant within 30 days.\n</codesect>\n"
        "<sourcenote>\n<p><b>Source.</b> 1985, 100:6. 2006, 296:2, eff. July 1, 2006.\n</p>\n</sourcenote>\n</body>\n</html>")


class NewHampshire(unittest.TestCase):
    def test_chapter(self):
        tmp = Path(tempfile.mkdtemp())
        folder = tmp / "src" / "LV" / "540-A"
        folder.mkdir(parents=True)
        (folder / "540-A-mrg.htm").write_bytes(PAGE.encode("cp1252"))
        manifest = nh.build(tmp / "src", tmp / "out")
        self.assertEqual(manifest["sections"], 2)
        text = (tmp / "out" / "title-LV" / "ch-540-A.md").read_text()
        self.assertIn("# New Hampshire RSA Title LV, Chapter 540-A (Prohibited Practices and Security Deposits)", text)
        self.assertIn("**Security Deposits**", text)
        self.assertIn("## § 540-A:6 — Procedure", text)
        block = fmt.section_block(text, "540-A:6")
        self.assertIn("I. (a) A landlord shall not demand", block)
        self.assertIn("\n(b) A landlord shall deliver a signed receipt.", block)
        self.assertNotIn("Source.", text)
        self.assertNotIn("540-A:6-a", text)
        citations = json.loads((tmp / "out" / "citations.json").read_text())
        self.assertEqual(citations["title-LV/ch-540-A.md#540-A:7"]["cite"], "N.H. Rev. Stat. Ann. § 540-A:7")
        self.assertEqual(citations["title-LV/ch-540-A.md#540-A:7"]["url"], "https://www.gencourt.state.nh.us/rsa/html/LV/540-A/540-A-7.htm")


if __name__ == "__main__":
    unittest.main()
