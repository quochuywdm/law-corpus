"""Builds a few tiny vbpl.vn document pages in their real Next.js format and checks scope, articles, groups, consolidated texts, left-out notes, citations and URLs."""
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from lawcorpus import fmt, vn_vbpl  # noqa: E402

SITE = "https://vbpl.vn/van-ban/chi-tiet/"
STYLE = "font-family: 'Times New Roman' , Times, serif;"

BLDS = f"""<html>
 <head></head>
 <body>
  <table style="border-collapse: collapse; width: 100%;" border="0"><tbody><tr>
   <td style="text-align: center;"><strong>QUỐC HỘI</strong><br>--------</td>
   <td style="text-align: center;"><strong>CỘNG HÒA XÃ HỘI CHỦ NGHĨA VIỆT NAM<br>Độc lập - Tự do - Hạnh phúc</strong></td>
  </tr></tbody></table>
  <p align="center"><strong>BỘ LUẬT</strong><br><strong>DÂN SỰ</strong>&nbsp;</p>
  <p><em>Căn cứ Hiến pháp nước Cộng hòa xã hội chủ nghĩa Việt Nam;</em></p>
  <p id="e14f7dba-df56-11f0-8e91-8f64eca68676" class="prov-part" style="{STYLE}" align="center"><strong>Phần thứ nhất <br>
     QUY ĐỊNH CHUNG</strong></p>
  <p id="e14f7dc4-df56-11f0-912a-e5c19db6667d" class="prov-chapter" style="{STYLE}" align="center"><strong>Chương I<br>
     NHỮNG QUY ĐỊNH CHUNG</strong></p>
  <p id="e14f7dce-df56-11f0-a8a3-1f2463043488" class="prov-article" style="{STYLE}"><strong>Điều 1. Phạm vi điều chỉnh</strong></p>
  <p class="prov-content" style="{STYLE}">Bộ luật này quy định địa vị pháp lý của cá nhân, pháp nhân.</p>
  <p id="e14f7fea-df56-11f0-a7b1-2d5aa8432bd3" class="prov-chapter" style="{STYLE}" align="center"><strong>Chương VIII</strong></p>
  <p id="e14f7fea-df56-11f0-a7b1-2d5aa8432bd3" class="prov-chapter" style="{STYLE}" align="center" data-merged="true"><strong>GIAO DỊCH DÂN SỰ</strong></p>
  <p id="e14f7ffe-df56-11f0-85f2-79fef7b631ed" class="prov-section" style="{STYLE}" align="center"><strong>Mục 1</strong></p>
  <p id="e14f7ffe-df56-11f0-85f2-79fef7b631ed" class="prov-section" style="{STYLE}" align="center" data-merged="true"><strong>&nbsp;GIAO DỊCH DÂN SỰ CÓ HIỆU LỰC</strong></p>
  <p id="e14f9142-df56-11f0-b988-8746faa5c3ae" class="prov-article" style="{STYLE}"><strong>Điều 117. Điều kiện có hiệu lực của giao dịch dân sự</strong></p>
  <p id="e14f914c-df56-11f0-bf5c-3f28f4d0c649" class="prov-clause" style="{STYLE}">1. Giao dịch dân sự có hiệu lực khi có đủ các điều kiện sau đây:</p>
  <p id="e14f9156-df56-11f0-85a6-3729ee78193c" class="prov-item" style="{STYLE}">a) Chủ thể có năng lực pháp luật dân sự, năng lực hành vi dân sự phù hợp với giao dịch dân sự được xác lập;</p>
  <p id="e14f9160-df56-11f0-97cb-1f429633da72" class="prov-item" style="{STYLE}">b) Chủ thể tham gia giao dịch dân sự hoàn toàn tự nguyện;</p>
  <p id="e14f9174-df56-11f0-ae48-c5ff9290c76e" class="prov-clause" style="{STYLE}">2. Hình thức của giao dịch dân sự là điều kiện có hiệu lực của giao dịch dân sự trong trường hợp luật có quy định.</p>
  <p id="e14f917e-df56-11f0-bf17-c337dcdaa30b" class="prov-article" style="{STYLE}"><strong>Điều 118. Diện tích tối thiểu</strong></p>
  <p class="prov-article" style="{STYLE}">Diện tích được tính như sau:</p>
  <table border="1"><tbody><tr><td><p>Loại đất</p></td><td><p>Diện tích</p></td></tr><tr><td><p>Đất ở</p></td><td><p>50 m<sup>2</sup></p></td></tr></tbody></table>
  <p id="e14fa000-df56-11f0-bf17-c337dcdaa30b" class="prov-article" style="{STYLE}"><strong>Điều 689. Hiệu lực thi hành</strong></p>
  <p class="prov-content" style="{STYLE}">Bộ luật này có hiệu lực thi hành từ ngày 01 tháng 01 năm 2017.</p>
  <p style="{STYLE}"><em>Bộ luật này đã được Quốc hội nước Cộng hòa xã hội chủ nghĩa Việt Nam khóa XIII, kỳ họp thứ 10 thông qua ngày 24 tháng 11 năm 2015.</em></p>
  <table border="0"><tbody><tr><td>&nbsp;</td><td><p><strong>CHỦ TỊCH QUỐC HỘI</strong></p><p><strong>Nguyễn Sinh Hùng</strong></p></td></tr></tbody></table>
  <p style="text-align: center;"><strong>PHỤ LỤC</strong></p>
  <p style="text-align: center;"><em>(Ban hành kèm theo Bộ luật Dân sự số 91/2015/QH13)</em></p>
  <p style="text-align: center;"><strong>PHỤ LỤC I</strong></p>
  <p style="text-align: center;"><strong>DANH MỤC TÀI SẢN</strong><br><em>(Ban hành kèm theo Bộ luật Dân sự số 91/2015/QH13)</em></p>
  <p style="text-align: center;"><strong>Mục 1</strong></p>
  <table border="1"><tbody><tr><td><p>TT</p></td><td><p>Tên tài sản</p></td></tr><tr><td><p>1.</p></td><td><p>Nhà ở</p></td></tr></tbody></table>
  <p style="text-align: center;"><strong>PHỤ LỤC II</strong></p>
  <p style="text-align: center;"><strong>DANH MỤC GIẤY TỜ</strong></p>
  <p>1. Giấy chứng nhận quyền sử dụng đất.</p>
 </body>
</html>"""

HIEN_PHAP = """<html>
 <head></head>
 <body>
  <p align="center"><strong>HIẾN PHÁP</strong></p>
  <p align="center"><strong>LỜI NÓI ĐẦU</strong></p>
  <p>Trải qua mấy nghìn năm lịch sử, Nhân dân Việt Nam lao động cần cù, sáng tạo.</p>
  <div><p id="faa230a0-eb80-11f0-927f-dd70671a6148" class="prov-chapter" align="center"><strong>Chương I <br>
     CHẾ ĐỘ CHÍNH TRỊ</strong></p></div>
  <p id="faa23100-eb80-11f0-927f-dd70671a6148" class="prov-article"><strong>Điều 1</strong></p>
  <p class="prov-content">Nước Cộng hòa xã hội chủ nghĩa Việt Nam là một nước độc lập, có chủ quyền, thống nhất và toàn vẹn lãnh thổ.</p>
  <p id="faa2311e-eb80-11f0-927f-dd70671a6148" class="prov-article"><strong>Điều 2</strong></p>
  <p class="prov-clause">1. Nhà nước Cộng hòa xã hội chủ nghĩa Việt Nam là nhà nước pháp quyền xã hội chủ nghĩa của Nhân dân, do Nhân dân, vì Nhân dân.</p>
  <p class="prov-clause">2. Thời hạn công bố, thời điểm có hiệu lực của Hiến pháp do Quốc hội quyết định. ———————————————————</p>
  <p>Hiến pháp này đã được Quốc hội nước Cộng hòa xã hội chủ nghĩa Việt Nam khóa XIII, kỳ họp thứ 6 thông qua ngày 28 tháng 11 năm 2013.</p>
 </body>
</html>"""

AMENDING = """<html><head><meta charset="utf-8"></head><body>
  <p><span>LUẬT</span></p>
  <p><span>SỬA ĐỔI, BỔ SUNG MỘT SỐ ĐIỀU CỦA LUẬT XUẤT BẢN</span></p>
  <p id="d4ec8a2e-47e9-4997-9c86-08861f66b78e" class="prov-article"><span><strong>Điều 1. Sửa đổi, bổ sung một số điều của Luật Xuất bản</strong></span></p>
  <p id="d4ec8a2f-47e9-4997-9c86-08861f66b78e" class="prov-clause"><span>1. Sửa đổi, bổ sung Điều 4 như sau:</span></p>
  <p class="prov-content"><span>“Điều 4. Giải thích từ ngữ</span></p>
  <p class="prov-content"><span>Xuất bản là quá trình tạo thành bản mẫu.”.</span></p>
  <p id="d4ec8a30-47e9-4997-9c86-08861f66b78e" class="prov-clause"><span>2. Bổ sung Điều 4a và Điều 4b vào sau Điều 4 như sau:</span></p>
  <p><span>“Điều 4a. Bản thảo</span></p>
  <p><span>Bản thảo là bản viết tay.</span></p>
  <p><span>Điều 4b. Bản mẫu</span></p>
  <p><span>Bản mẫu là bản hoàn chỉnh.”.</span></p>
  <p id="d4ec8a31-47e9-4997-9c86-08861f66b78e" class="prov-article"><span><strong>Điều 2. Hiệu lực thi hành</strong></span></p>
  <p class="prov-content"><span>Luật này có hiệu lực thi hành từ ngày 01 tháng 01 năm 2026.</span></p>
  <p><span><em>Luật này được Quốc hội nước Cộng hòa xã hội chủ nghĩa Việt Nam khóa XV, kỳ họp thứ 9 thông qua ngày 24 tháng 6 năm 2025.</em></span></p>
</body></html>"""

ORDINANCE = f"""<html><head></head><body>
  <p id="aa000001-0000-0000-0000-000000000001" class="prov-article" style="{STYLE}"><strong>Điều 1. Phạm vi điều chỉnh</strong></p>
  <p class="prov-content" style="{STYLE}">Văn bản gốc chưa sửa đổi.</p>
</body></html>"""

VBHN_NEW = """<html>
 <head><meta charset="utf-8"><style>p { margin: 0; }</style><script>document.addEventListener('click', function(e) {});</script></head>
 <body>
  <main class="docx-viewport"><article class="docx-page" data-page-width-pt="595.4">
    <table border="0" class="prov-table"><tbody><tr>
       <td><p data-para-id="6B8B8D6F"><span><strong>VĂN BẢN HỢP NHẤT</strong></span></p><p data-para-id="06003758"><span>Số: 123/2026/VBHN-PL-VPQH</span></p></td>
       <td><p data-para-id="5157CEC9"><span><strong>CỘNG HÒA XÃ HỘI CHỦ NGHĨA VIỆT NAM</strong></span></p></td>
    </tr></tbody></table>
    <p data-para-id="6F6D8118"><span><strong>PHÁP LỆNH</strong></span></p>
    <p data-para-id="121092DA"><span>Pháp lệnh Ưu đãi người có công với cách mạng số <a href="/van-ban/chi-tiet/146606" target="_blank" rel="noopener noreferrer">02/2020/UBTVQH14</a> ngày 09 tháng 12 năm 2020, có hiệu lực kể từ ngày 01 tháng 7 năm 2021, được sửa đổi, bổ sung bởi:</span></p>
    <p data-para-id="127BBC77"><span>Pháp lệnh số 05/2026/UBTVQH16 ngày 21 tháng 7 năm 2026.</span></p>
    <p data-para-id="3C9DEB3C"><span><em>Ủy ban Thường vụ Quốc hội ban hành Pháp lệnh Ưu đãi người có công với cách mạng.</em></span><sup class="footnote-ref"><em>[1]</em></sup></p>
    <p id="d8f16061-996c-4779-8939-7dda731d064a" class="prov-chapter"><span><strong>Chương I</strong></span></p>
    <p data-para-id="11562974"><span><strong>NHỮNG QUY ĐỊNH CHUNG</strong></span><sup>4</sup></p>
    <p id="ad5e8bac-85d1-45f3-b55c-17f7ad959857" class="prov-article"><span><strong>Điều 1. Phạm vi điều chỉnh</strong></span><sup class="footnote-ref"><em>[2]</em></sup></p>
    <p class="prov-content"><span>Pháp lệnh này quy định về chế độ ưu đãi người có công với cách mạng</span><a href="#" target="_blank" rel="noopener"><span style="text-decoration: underline; color: #0000ff;">[5]</span></a><span>.</span></p>
    <p id="ad5e8bad-85d1-45f3-b55c-17f7ad959857" class="prov-article"><span><strong>Điều 5a. Trợ cấp một lần</strong></span></p>
    <p class="prov-clause"><span>1. Người có công được trợ cấp một lần.</span><span style="vertical-align: super; font-size: 8.5pt">[3]</span></p>
    <p data-para-id="5A0C11D2"><span><strong>Phụ lục<br><br>MẪU GIẤY CHỨNG NHẬN</strong><br><em>(Ban hành kèm theo Pháp lệnh số 02/2020/UBTVQH14)</em></span></p>
    <p data-para-id="5A0C11D3"><span>Mẫu số 01: Giấy chứng nhận người có công.</span></p>
    <p data-para-id="3B0FFD19">&nbsp;</p>
    <p><span>Nơi nhận:</span></p>
    <p><span>- Văn phòng Chính phủ (để đăng Công báo);</span></p>
    <p><span>XÁC THỰC VĂN BẢN HỢP NHẤT</span></p>
    <p><span>CHỦ NHIỆM</span></p>
  </article></main>
  <hr class="footnotes-sep">
  <section class="footnotes"><ol class="footnotes-list">
    <li id="fn-1" class="footnote-item"><p>Pháp lệnh số 05/2026/UBTVQH16 có căn cứ ban hành như sau: <a href="#fnref-1" class="footnote-backref">↩</a></p></li>
    <li id="fn-2" class="footnote-item"><p>Điều này được sửa đổi, bổ sung theo quy định tại khoản 1 Điều 1 của Pháp lệnh số 05/2026/UBTVQH16. <a href="#fnref-2" class="footnote-backref">↩</a></p></li>
  </ol></section>
 </body>
</html>"""

VBHN_OLD = """<html><head></head><body>
  <p>Pháp lệnh Ưu đãi người có công với cách mạng số 02/2020/UBTVQH14 ngày 09 tháng 12 năm 2020, được sửa đổi, bổ sung bởi:</p>
  <p id="bb000001-0000-0000-0000-000000000001" class="prov-article"><strong>Điều 1. Phạm vi điều chỉnh</strong></p>
  <p class="prov-content">Bản hợp nhất cũ.</p>
</body></html>"""

RESOLUTION = """<html><head></head><body>
  <p id="cc000001-0000-0000-0000-000000000001" class="prov-article"><strong>Điều 1. Phạm vi điều chỉnh và đối tượng áp dụng</strong></p>
  <p class="prov-clause">1. Nghị quyết này quy định thí điểm một số cơ chế, chính sách đặc thù phát triển Thành phố Hồ Chí Minh.</p>
  <p>Nghị quyết này được Quốc hội nước Cộng hòa xã hội chủ nghĩa Việt Nam khóa XV, kỳ họp thứ 5 thông qua ngày 24 tháng 6 năm 2023.</p>
</body></html>"""

POINTS = """<html><head></head><body>
  <p align="center"><strong>NGHỊ QUYẾT</strong></p>
  <p align="center"><strong>QUỐC HỘI</strong></p>
  <p><em>Căn cứ Hiến pháp nước Cộng hòa xã hội chủ nghĩa Việt Nam;</em></p>
  <p><strong>QUYẾT NGHỊ:</strong></p>
  <p>1. Thực hiện thí điểm cấp thị thực điện tử cho người nước ngoài nhập cảnh Việt Nam trong thời gian 02 năm.</p>
  <p>2. Chính phủ quy định danh sách nước có công dân được cấp thị thực điện tử.</p>
  <p>Nghị quyết này được Quốc hội nước Cộng hòa xã hội chủ nghĩa Việt Nam khóa XIV, kỳ họp thứ 2 thông qua ngày 22 tháng 11 năm 2016.</p>
</body></html>"""

ONE_ARTICLE = """<html><head></head><body><p id="dd000001-0000-0000-0000-000000000001" class="prov-article"><strong>Điều 1. Phạm vi</strong></p><p class="prov-content">Nội dung.</p></body></html>"""

ISSUER_QH = [{"agencyName": "Quốc hội", "agencyCode": "QH", "orderIndex": 1}]
ISSUER_UB = [{"agencyName": "Uỷ ban Thường vụ Quốc hội", "agencyCode": "UBTVQH", "orderIndex": 1}]
ISSUER_VPQH = [{"agencyName": "Văn phòng Quốc hội", "agencyCode": "VPQH", "orderIndex": 1}]
IN_FORCE = {"name": "Còn hiệu lực", "code": "CHL"}
PARTLY = {"name": "Hết hiệu lực một phần", "code": "HHL1P"}
EXPIRED = {"name": "Hết hiệu lực toàn bộ", "code": "HHL"}


def meta(doc_id, kind, code, number, title, status, issuers, issued, effective="2000-01-01", group="VBQPPL"):
    return {
        "id": doc_id, "docType": {"name": kind, "code": code, "parentCode": group}, "docGroup": group, "docNum": number, "title": title,
        "issueDate": f"{issued}T00:00:00", "effFrom": f"{effective}T00:00:00", "effTo": None, "effStatus": status, "status": "Publish",
        "agencyName": issuers[0]["agencyName"], "documentIssues": issuers, "documentRelatedList": [], "provisionTree": None,
        "isConsolidatedDocument": code == "VBHN", "hasContent": True,
    }


def push(text):
    """One script tag as Next.js writes it: a JSON array whose string has < and > escaped."""
    return "<script>self.__next_f.push(" + json.dumps([1, text], ensure_ascii=False).replace("<", "\\u003c").replace(">", "\\u003e") + ")</script>"


def page(doc, content):
    """A document page in vbpl.vn's real shape: the full text as a "T" text chunk, initialDoc pointing at it with "$2b"."""
    doc = dict(doc, documentContent={"id": doc["id"], "title": None, "content": "$2b"})
    tree = [["$", "script", None, {"type": "application/ld+json"}], ["$", "$29", None, {"children": ["$", "$L2a", None, {"params": {"locale": "vi", "category": "chi-tiet", "id": doc["id"]}, "initialDoc": doc}]}]]
    size = len(content.encode("utf-8"))
    middle = len(content) // 2
    # A text row has no line end, so the next row can start right after it, as the JSON-LD row does here.
    ld = json.dumps({"@type": "Legislation", "name": doc["title"]}, ensure_ascii=False)
    return "".join([
        "<!DOCTYPE html><html lang=\"vi\"><head><title>CSDL quốc gia về pháp luật</title></head><body>",
        "<script>self.__next_f.push([0])</script>",
        push('1:HL["/_next/static/css/a5ad07084b65733b.css","style"]\n'),
        push(f"29:T{len(ld.encode('utf-8')):x},{ld}2b:T{size:x}," + content[:middle]),
        push(content[middle:]),
        push("d:" + json.dumps(tree, ensure_ascii=False, separators=(",", ":")) + "\n"),
        "</body></html>",
    ])


DOCS = [
    ("bo-luat-dan-su-so-91-2015-qh13--95942", meta("95942", "Bộ luật", "BL", "91/2015/QH13", "Bộ luật Dân sự số 91/2015/QH13", IN_FORCE, ISSUER_QH, "2015-11-24", "2017-01-01"), BLDS),
    ("hien-phap-nam-2013--32801", meta("32801", "Hiến pháp", "HP", None, "Hiến pháp năm 2013", PARTLY, ISSUER_QH, "2013-11-28", "2014-01-01", group=None), HIEN_PHAP),
    ("luat-sua-doi-bo-sung-mot-so-dieu-cua-luat-xuat-ban-so-09-2025-qh15--6821a010-ea0b-11f1-821a-ebc30eb00157", meta("6821a010-ea0b-11f1-821a-ebc30eb00157", "Luật", "Lu", "09/2025/QH15", "Luật SỬA ĐỔI, BỔ SUNG MỘT SỐ ĐIỀU CỦA LUẬT XUẤT BẢN số 09/2025/QH15", IN_FORCE, ISSUER_QH, "2025-06-24", "2026-01-01"), AMENDING),
    ("phap-lenh-so-02-2020-ubtvqh14-uu-dai-nguoi-co-cong-voi-cach-mang--146606", meta("146606", "Pháp lệnh", "PL", "02/2020/UBTVQH14", "Pháp lệnh số 02/2020/UBTVQH14 Ưu đãi người có công với cách mạng", IN_FORCE, ISSUER_UB, "2020-12-09", "2021-07-01"), ORDINANCE),
    ("van-ban-hop-nhat-ve-uu-dai-nguoi-co-cong-voi-cach-mang-so-123-2026-vbhn-pl-vpqh--33dd8470-dcb6-11f1-bf71-e59b73869ebe", meta("33dd8470-dcb6-11f1-bf71-e59b73869ebe", "Văn bản hợp nhất", "VBHN", "123/2026/VBHN-PL-VPQH", "Văn bản hợp nhất Về ưu đãi người có công với cách mạng số 123/2026/VBHN-PL-VPQH", None, ISSUER_VPQH, "2026-08-05", group="VBHN"), VBHN_NEW),
    ("van-ban-hop-nhat-so-01-vbhn-vpqh-phap-lenh-uu-dai-nguoi-co-cong-voi-cach-mang--170001", meta("170001", "Văn bản hợp nhất", "VBHN", "01/VBHN-VPQH", "Văn bản hợp nhất số 01/VBHN-VPQH Pháp lệnh Ưu đãi người có công với cách mạng", None, ISSUER_VPQH, "2023-01-10", group="VBHN"), VBHN_OLD),
    ("nghi-quyet-so-98-2023-qh15-ve-thi-diem-mot-so-co-che-chinh-sach-dac-thu-phat-trien-thanh-pho-ho-chi-minh--160001", meta("160001", "Nghị quyết", "NQ", "98/2023/QH15", "Nghị quyết số 98/2023/QH15 về thí điểm một số cơ chế, chính sách đặc thù phát triển Thành phố Hồ Chí Minh", IN_FORCE, ISSUER_QH, "2023-06-24", "2023-08-01"), RESOLUTION),
    ("luat-dat-dai-so-45-2013-qh13--32833", meta("32833", "Luật", "Lu", "45/2013/QH13", "Luật Đất đai số 45/2013/QH13", EXPIRED, ISSUER_QH, "2013-11-29", "2014-07-01"), ONE_ARTICLE),
    ("luat-tuong-lai-so-99-2098-qh99--990001", meta("990001", "Luật", "Lu", "99/2098/QH99", "Luật Tương lai số 99/2098/QH99", IN_FORCE, ISSUER_QH, "2098-01-01", "2099-01-01"), ONE_ARTICLE),
    ("nghi-quyet-so-32-2025-qh15-ve-du-toan-ngan-sach-nha-nuoc-nam-2026--990002", meta("990002", "Nghị quyết", "NQ", "32/2025/QH15", "Nghị quyết số 32/2025/QH15 Về dự toán ngân sách nhà nước năm 2026", IN_FORCE, ISSUER_QH, "2025-11-13", "2025-11-13"), ONE_ARTICLE),
    ("nghi-quyet-so-30-2016-qh14-ve-thuc-hien-thi-diem-cap-thi-thuc-dien-tu--115662", meta("115662", "Nghị quyết", "NQ", "30/2016/QH14", "Nghị quyết số 30/2016/QH14 về thực hiện thí điểm cấp thị thực điện tử cho người nước ngoài nhập cảnh Việt Nam", IN_FORCE, ISSUER_QH, "2016-11-22", "2017-02-01"), POINTS),
]


class Vietnamese(unittest.TestCase):
    def test_page_data(self):
        doc = vn_vbpl.page_data(page(DOCS[0][1], BLDS))
        self.assertEqual(doc["docNum"], "91/2015/QH13")
        self.assertEqual(doc["documentContent"]["content"], BLDS)

    def test_sitemap(self):
        index = """<sitemapindex>
  <!-- Trang tĩnh -->
  <sitemap><loc>https://vbpl.vn/sitemap/0.xml</loc></sitemap>
  <!-- Trung ương -->
  <sitemap><loc>https://vbpl.vn/sitemap/1.xml</loc></sitemap>
  <sitemap><loc>https://vbpl.vn/sitemap/2.xml</loc></sitemap>
  <!-- Địa phương -->
  <sitemap><loc>https://vbpl.vn/sitemap/13.xml</loc></sitemap>
</sitemapindex>"""
        self.assertEqual(vn_vbpl.central_parts(index), ["https://vbpl.vn/sitemap/1.xml", "https://vbpl.vn/sitemap/2.xml"])
        picked = [s for s in [d[0] for d in DOCS] + ["nghi-dinh-so-129-2025-nd-cp-quy-dinh--178294", "nghi-quyet-so-35-2023-ubtvqh15-ve-sap-xep--160002", "van-ban-hop-nhat-so-26-vbhn-btc-thong-tu--81a39110"] if vn_vbpl.CANDIDATE.match(s)]
        self.assertEqual(len(picked), len(DOCS))

    def test_build(self):
        tmp = Path(tempfile.mkdtemp())
        src, out = tmp / "src", tmp / "out"
        (src / "docs").mkdir(parents=True)
        for slug, doc, content in DOCS:
            record = {"url": SITE + slug, "doc": vn_vbpl.page_data(page(doc, content))}
            (src / "docs" / f"{doc['id']}.json").write_text(json.dumps(record, ensure_ascii=False), encoding="utf-8")
        manifest = vn_vbpl.build(src, out)
        self.assertEqual(manifest["documents"], 6)
        self.assertEqual(manifest["sections"], 6 + 3 + 2 + 3 + 1 + 1)
        self.assertEqual(manifest["consolidated_texts_used"], 1)
        self.assertEqual(manifest["not_yet_in_effect"], ["Luật Tương lai số 99/2098/QH99"])
        # vbpl.vn files a budget resolution as normative; its title leaves it out.
        self.assertEqual(manifest["resolutions_not_normative"], 1)
        self.assertFalse((out / "45-2013-qh13.md").exists())
        self.assertFalse((out / "nq-32-2025-qh15.md").exists())

        blds = (out / "91-2015-qh13.md").read_text(encoding="utf-8")
        self.assertIn("# Bộ luật Dân sự số 91/2015/QH13", blds)
        for group in ("**Phần thứ nhất QUY ĐỊNH CHUNG**", "**Chương I NHỮNG QUY ĐỊNH CHUNG**", "**Chương VIII GIAO DỊCH DÂN SỰ**", "**Mục 1 GIAO DỊCH DÂN SỰ CÓ HIỆU LỰC**"):
            self.assertIn(group, blds)
        self.assertIn("## § 117 — Điều kiện có hiệu lực của giao dịch dân sự\n\n1. Giao dịch dân sự có hiệu lực khi có đủ các điều kiện sau đây:\na) Chủ thể có năng lực pháp luật dân sự, năng lực hành vi dân sự phù hợp với giao dịch dân sự được xác lập;\nb) Chủ thể tham gia giao dịch dân sự hoàn toàn tự nguyện;\n2. Hình thức", blds)
        # A paragraph wrongly marked as an article stays in its article, and a table keeps one line per row.
        self.assertIn("## § 118 — Diện tích tối thiểu\n\nDiện tích được tính như sau:\nLoại đất | Diện tích\nĐất ở | 50 m²\n", blds)
        # Each appendix after the signature is a block; headings inside it stay in its text.
        self.assertIn("## § Phụ lục I — DANH MỤC TÀI SẢN\n\n(Ban hành kèm theo Bộ luật Dân sự số 91/2015/QH13)\nMục 1\nTT | Tên tài sản\n1. | Nhà ở\n", blds)
        self.assertIn("## § Phụ lục II — DANH MỤC GIẤY TỜ\n\n1. Giấy chứng nhận quyền sử dụng đất.", blds)
        self.assertNotIn("## § Phụ lục\n", blds)
        # The header, the passing sentence and the signature are not law text.
        for absent in ("QUỐC HỘI", "Độc lập", "Căn cứ Hiến pháp", "thông qua", "Nguyễn Sinh Hùng"):
            self.assertNotIn(absent, blds)

        constitution = (out / "hien-phap-2013.md").read_text(encoding="utf-8")
        self.assertIn("## § Lời nói đầu\n\nTrải qua mấy nghìn năm lịch sử", constitution)
        self.assertIn("**Chương I CHẾ ĐỘ CHÍNH TRỊ**", constitution)
        self.assertIn("## § 2\n\n1. Nhà nước Cộng hòa xã hội chủ nghĩa Việt Nam là nhà nước pháp quyền", constitution)
        self.assertIn("do Quốc hội quyết định.\n", constitution)
        self.assertNotIn("———", constitution)
        self.assertNotIn("khóa XIII", constitution)

        # Articles quoted inside an amending law stay in the article that quotes them.
        amending = (out / "09-2025-qh15.md").read_text(encoding="utf-8")
        self.assertIn("# Luật sửa đổi, bổ sung một số điều của Luật Xuất bản số 09/2025/QH15", amending)
        self.assertEqual([line for line in amending.splitlines() if line.startswith("## § ")], ["## § 1 — Sửa đổi, bổ sung một số điều của Luật Xuất bản", "## § 2 — Hiệu lực thi hành"])
        self.assertIn("“Điều 4. Giải thích từ ngữ\nXuất bản là quá trình tạo thành bản mẫu.”.\n2. Bổ sung Điều 4a và Điều 4b", amending)
        self.assertIn("Điều 4b. Bản mẫu\nBản mẫu là bản hoàn chỉnh.”.", amending)

        # The ordinance is built from its newest consolidated text, without footnotes or the certification.
        ordinance = (out / "02-2020-ubtvqh14.md").read_text(encoding="utf-8")
        self.assertIn("# Pháp lệnh Ưu đãi người có công với cách mạng số 02/2020/UBTVQH14", ordinance)
        self.assertIn('consolidated: "Văn bản hợp nhất số 123/2026/VBHN-PL-VPQH (2026-08-05)"', ordinance)
        self.assertIn("**Chương I NHỮNG QUY ĐỊNH CHUNG**", ordinance)
        self.assertIn("## § 5a — Trợ cấp một lần\n\n1. Người có công được trợ cấp một lần.\n", ordinance)
        self.assertIn("## § 1 — Phạm vi điều chỉnh\n\nPháp lệnh này quy định về chế độ ưu đãi người có công với cách mạng.\n", ordinance)
        # In a consolidated text an appendix can follow the last article with no passing sentence between them.
        self.assertIn("## § Phụ lục — MẪU GIẤY CHỨNG NHẬN\n\n(Ban hành kèm theo Pháp lệnh số 02/2020/UBTVQH14)\nMẫu số 01: Giấy chứng nhận người có công.\n", ordinance)
        for absent in ("Văn bản gốc", "Bản hợp nhất cũ", "[", "Nơi nhận", "XÁC THỰC", "CHỦ NHIỆM", "khoản 1 Điều 1 của Pháp lệnh số 05/2026", "↩"):
            self.assertNotIn(absent, ordinance)

        citations = json.loads((out / "citations.json").read_text(encoding="utf-8"))
        self.assertEqual(citations["91-2015-qh13.md#117"], {"cite": "Điều 117 Bộ luật Dân sự số 91/2015/QH13", "url": SITE + "bo-luat-dan-su-so-91-2015-qh13--95942?go=e14f9142-df56-11f0-b988-8746faa5c3ae"})
        self.assertEqual(citations["hien-phap-2013.md#2"]["cite"], "Điều 2 Hiến pháp năm 2013")
        self.assertEqual(citations["hien-phap-2013.md#Lời nói đầu"]["url"], SITE + "hien-phap-nam-2013--32801")
        self.assertEqual(citations["02-2020-ubtvqh14.md#1"], {"cite": "Điều 1 Pháp lệnh Ưu đãi người có công với cách mạng số 02/2020/UBTVQH14", "url": SITE + DOCS[4][0] + "?go=ad5e8bac-85d1-45f3-b55c-17f7ad959857"})
        self.assertEqual(citations["nq-98-2023-qh15.md#1"]["cite"], "Điều 1 Nghị quyết số 98/2023/QH15")
        # A resolution of numbered points with no Điều is one block, from "QUYẾT NGHỊ:" to the passing sentence.
        points = (out / "nq-30-2016-qh14.md").read_text(encoding="utf-8")
        self.assertIn("## § Nội dung\n\n1. Thực hiện thí điểm cấp thị thực điện tử", points)
        self.assertNotIn("Căn cứ", points)
        self.assertEqual(citations["nq-30-2016-qh14.md#Nội dung"]["cite"], "Nghị quyết số 30/2016/QH14")
        samples = [("Điều 117 Bộ luật Dân sự số 91/2015/QH13", "phù hợp với giao dịch dân sự được xác lập"), ("Điều 2 Hiến pháp năm 2013", "do Nhân dân, vì Nhân dân.")]
        self.assertEqual(fmt.check(out, samples, 12), [])


if __name__ == "__main__":
    unittest.main()
