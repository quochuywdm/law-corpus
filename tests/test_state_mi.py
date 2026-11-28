"""Builds a tiny Michigan chapter file in the Legislature's XML format and checks sections, history removal and citations."""
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from lawcorpus import fmt  # noqa: E402
from lawcorpus.states import mi  # noqa: E402

CHAPTER = """<?xml version="1.0" encoding="utf-16"?>
<MCLChapterInfo>
  <Repealed>false</Repealed>
  <Name>554</Name>
  <Title>REAL AND PERSONAL PROPERTY</Title>
  <MCLDocumentInfoCollection>
    <MCLStatuteInfo>
      <Repealed>true</Repealed>
      <Name>Act 1 of 1900</Name>
      <Heading>OLD ACT</Heading>
      <MCLDocumentInfoCollection />
    </MCLStatuteInfo>
    <MCLStatuteInfo>
      <Repealed>false</Repealed>
      <HistoryText>&lt;HistoryData&gt;1972, Act 348, Eff. Apr. 1, 1973&lt;/HistoryData&gt;</HistoryText>
      <Name>Act 348 of 1972</Name>
      <Heading>LANDLORD AND TENANT RELATIONSHIPS</Heading>
      <MCLDocumentInfoCollection>
        <MCLSectionInfo>
          <Repealed>false</Repealed>
          <HistoryText>&lt;HistoryData&gt;1972, Act 348, Eff. Apr. 1, 1973&lt;/HistoryData&gt;</HistoryText>
          <MCLNumber>554.602</MCLNumber>
          <CatchLine>Security deposit; amount.</CatchLine>
          <BodyText>&lt;Section-Number&gt;Sec. 2.&lt;/Section-Number&gt;&lt;Paragraph&gt;&lt;Paragraph-Number&gt;(1)&lt;/Paragraph-Number&gt;&lt;P&gt;A security deposit shall not exceed 1 1/2 &lt;Emph EmphType="italic"&gt;months'&lt;/Emph&gt; rent.&lt;/P&gt;&lt;/Paragraph&gt;&lt;Paragraph&gt;&lt;P&gt;(a) The landlord keeps it.&lt;/P&gt;&lt;/Paragraph&gt;</BodyText>
        </MCLSectionInfo>
        <MCLSectionInfo>
          <Repealed>true</Repealed>
          <MCLNumber>554.603</MCLNumber>
          <CatchLine>Repealed. 1990, Act 1, Eff. Jan. 1, 1991.</CatchLine>
          <BodyText />
        </MCLSectionInfo>
      </MCLDocumentInfoCollection>
    </MCLStatuteInfo>
  </MCLDocumentInfoCollection>
</MCLChapterInfo>
"""


class Michigan(unittest.TestCase):
    def test_chapter(self):
        tmp = Path(tempfile.mkdtemp())
        src, out = tmp / "src", tmp / "out"
        src.mkdir()
        (src / "ch-554.xml").write_bytes(CHAPTER.encode("utf-16"))
        manifest = mi.build(src, out)
        self.assertEqual(manifest["sections"], 1)
        text = (out / "ch-554.md").read_text()
        self.assertIn("# Michigan Compiled Laws Chapter 554: Real and Personal Property", text)
        self.assertIn("**Act 348 of 1972: Landlord and Tenant Relationships**", text)
        self.assertNotIn("Old Act", text)
        block = fmt.section_block(text, "554.602")
        self.assertIn("## § 554.602 — Security deposit; amount", block)
        self.assertIn("(1) A security deposit shall not exceed 1 1/2 months' rent.", block)
        self.assertIn("(a) The landlord keeps it.", block)
        self.assertNotIn("Sec. 2.", block)
        self.assertNotIn("1972, Act 348", text)
        self.assertIsNone(fmt.section_block(text, "554.603"))
        citation = json.loads((out / "citations.json").read_text())["ch-554.md#554.602"]
        self.assertEqual(citation["cite"], "Mich. Comp. Laws § 554.602")
        self.assertEqual(citation["url"], "https://www.legislature.mi.gov/Laws/MCL?objectName=mcl-554-602")


if __name__ == "__main__":
    unittest.main()
