"""Builds a tiny Bộ pháp điển zip in the real download's layout and checks articles, source notes, names in citations and empty articles."""
import json
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from lawcorpus import fmt, vn_phapdien  # noqa: E402

TREE = [{"id": "t1", "label": "Chủ đề số 9 : Dân sự", "children": [{"id": "h1", "label": "Dân sự", "codePd": "9.1", "children": []}]}]
PAGE = ('<body class="document"><main><h1 class="category-title"><span>ĐỀ MỤC 01</span><br>Dân sự</h1>'
        '<section id="a"><h2 class="division-title">Chương I<br><span>Những quy định chung</span></h2>'
        '<section id="b"><h2 class="article-title">Điều 9.1.LQ.117. Điều kiện có hiệu lực của giao dịch dân sự</h2>'
        '<p class="structure-note">(<a href="https://vbpl.vn/van-ban/chi-tiet/95942?go=x">Điều 117 Bộ luật số 91/2015/QH13 Dân sự ngày 24/11/2015 của Quốc hội, có hiệu lực thi hành kể từ ngày 01/01/2017 </a>)</p>'
        '<div class="structure-content"><p>1. Giao dịch dân sự có hiệu lực khi có đủ các điều kiện sau đây:</p><p>b) Chủ thể tham gia giao dịch dân sự hoàn toàn tự nguyện;</p></div>'
        '<p class="structure-instruction"><a href="x">Điều này có nội dung liên quan đến Điều 9.1.LQ.1</a></p></section>'
        '<section id="c"><h2 class="article-title">Điều 9.1.LQ.118.</h2><p class="structure-note">(<a href="y">Điều 118 Bộ luật số 91/2015/QH13</a>)</p>'
        '<div class="structure-content"><table><tr><td><p>1</p></td><td><p>Mục</p></td></tr></table></div></section>'
        '<section id="d"><h2 class="article-title">Điều 9.1.LQ.119. Không có nội dung</h2><p class="structure-note">(Điều 119 Bộ luật số 91/2015/QH13)</p></section>'
        '</section></main></body>')


class PhapDien(unittest.TestCase):
    def test_build(self):
        tmp = Path(tempfile.mkdtemp())
        (tmp / "src").mkdir()
        with zipfile.ZipFile(tmp / "src/BoPhapDien.zip", "w") as z:
            z.writestr("jsonData.js", "window.boPhapDienData = " + json.dumps(TREE, ensure_ascii=False) + ";")
            z.writestr("demuc/h1.html", PAGE)
        (tmp / "src/version").write_text("29112026")
        manifest = vn_phapdien.build(tmp / "src", tmp / "out")
        self.assertEqual(manifest["sections"], 2)
        citations = json.loads((tmp / "out/citations.json").read_text())
        self.assertEqual(citations["de-muc-9.1.md#9.1.LQ.117"]["cite"], "Điều 117 Bộ luật Dân sự số 91/2015/QH13")
        self.assertEqual(citations["de-muc-9.1.md#9.1.LQ.117"]["url"], "https://vbpl.vn/van-ban/chi-tiet/95942?go=x")
        text = (tmp / "out/de-muc-9.1.md").read_text()
        block = fmt.section_block(text, "9.1.LQ.117")
        self.assertIn("Nguồn: Điều 117 Bộ luật số 91/2015/QH13 Dân sự", block)
        self.assertIn("hoàn toàn tự nguyện", block)
        self.assertNotIn("nội dung liên quan", text)
        self.assertIn("1 | Mục", fmt.section_block(text, "9.1.LQ.118"))
        self.assertIn("**Chương I Những quy định chung**", text)
        self.assertIn("29/11/2026", manifest["attribution"])


if __name__ == "__main__":
    unittest.main()
