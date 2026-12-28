"""
Kho tri thức Dự toán & Quản lý Chi phí Xây dựng 2026–2027 cho QS BRIDGE & ROAD AUTOMATION.
Đồng bộ 100% với hệ thống văn bản hiệu lực từ 01/07/2026:
- Nghị định 206/2026/NĐ-CP (Quản lý chi phí đầu tư xây dựng)
- Thông tư 36/2026/TT-BXD (Xác định & quản lý chi phí ĐTXD — Bảng 3.3, 3.5, 3.6, 3.7, 3.8)
- Thông tư 37/2026/TT-BXD (Phương pháp xác định đơn giá nhân công & giá ca máy)
- Thông tư 38/2026/TT-BXD (Hệ thống định mức xây dựng mới, gồm Chương AM vận chuyển)
- Nghị quyết 202/2025/QH15 (34 Tỉnh/Thành phố sau sáp nhập)
- Nghị định 293/2025/NĐ-CP (Lương tối thiểu vùng 2026) & NĐ 399/2026/NĐ-CP (2027)
"""
from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path
from typing import Any, Dict, List, Optional

DATA_JSON_PATH = Path(__file__).resolve().parent / "data" / "du_toan_2026_web.json"


@lru_cache(maxsize=1)
def load_du_toan_dataset() -> Dict[str, Any]:
    if DATA_JSON_PATH.exists():
        return json.loads(DATA_JSON_PATH.read_text(encoding="utf-8"))
    return {
        "norms": [],
        "bang_33": {},
        "bang_37": {},
        "bang_35_36": {},
        "provinces_34": [],
        "wage_regimes": {},
        "labor_groups": [],
        "labor_grades": {},
        "road_classes": [],
        "machines_sample": [],
    }


CATEGORIES: List[Dict[str, Any]] = [
    {
        "slug": "van-ban-quy-dinh",
        "name": "Văn bản quy định nhà nước",
        "short_name": "Văn bản quy định",
        "description": "Nghị định 206/2026/NĐ-CP, Thông tư 36, 37, 38/2026/TT-BXD, quy định BIM bắt buộc từ 01/7/2026 và các văn bản quản lý chi phí đầu tư xây dựng đang có hiệu lực.",
        "tag": "PHÁP LÝ 2026",
        "accent": "#2868B2",
    },
    {
        "slug": "dinh-muc",
        "name": "Định mức",
        "short_name": "Định mức",
        "description": "Hệ thống định mức dự toán xây dựng công trình theo Thông tư 38/2026/TT-BXD: định mức cầu đường, dân dụng, khảo sát, lắp đặt và vận chuyển Chương AM.",
        "tag": "TT 38/2026",
        "accent": "#0F766E",
    },
    {
        "slug": "don-gia",
        "name": "Đơn giá",
        "short_name": "Đơn giá",
        "description": "Đơn giá xây dựng theo 34 Tỉnh/Thành mới (NQ 202/2025/QH15), đơn giá nhân công 11 nhóm, giá ca máy TT 37/2026 và khung lương tối thiểu vùng 2026–2027.",
        "tag": "34 TỈNH/THÀNH",
        "accent": "#B45309",
    },
    {
        "slug": "thu-vien-tai-lieu",
        "name": "Thư viện tài liệu",
        "short_name": "Thư viện tài liệu",
        "description": "Hướng dẫn bóc tách khối lượng, quy tắc đo bóc không đếm trùng, chỉ tiêu tự kiểm thẩm tra, dự toán mẫu cầu đường và biểu mẫu hồ sơ chuẩn.",
        "tag": "KỸ THUẬT QS",
        "accent": "#1D4ED8",
    },
    {
        "slug": "phan-mem-du-toan",
        "name": "Phần mềm dự toán",
        "short_name": "Phần mềm dự toán",
        "description": "Quy trình lập dự toán tự động trên QS Bridge & Road Automation: liên kết khối lượng PDF/CAD/BIM sang Tiên lượng, Chiết tính và Excel công thức sống.",
        "tag": "TỰ ĐỘNG HÓA",
        "accent": "#0369A1",
    },
    {
        "slug": "cong-cu-mien-phi",
        "name": "Phần mềm & Công cụ dự toán miễn phí",
        "short_name": "Công cụ miễn phí",
        "description": "Các công cụ tra cứu định mức online, nội suy Chi phí chung Bảng 3.3, tính Tổng hợp kinh phí Bảng 3.8 TT 36/2026 và tính cước vận chuyển miễn phí.",
        "tag": "TRA CỨU ONLINE",
        "accent": "#047857",
    },
]

CATEGORY_BY_SLUG: Dict[str, Dict[str, Any]] = {c["slug"]: c for c in CATEGORIES}


ARTICLES: List[Dict[str, Any]] = [
    # =========================================================================
    # 1. VĂN BẢN QUY ĐỊNH NHÀ NƯỚC (5 bài)
    # =========================================================================
    {
        "slug": "lap-du-toan-theo-thong-tu-36-37-38-2026",
        "category": "van-ban-quy-dinh",
        "day": "03",
        "month": "Th12",
        "date_iso": "2026-12-03",
        "diagram": "flow",
        "badge": "LOẠT BÀI KHỐI LƯỢNG & DỰ TOÁN 2026",
        "title": "Lập dự toán theo Thông tư 36, 37, 38/2026/TT-BXD: từ bảng khối lượng đến bảng tổng hợp chi phí",
        "excerpt": "Hướng dẫn đầy đủ quy trình lập dự toán xây dựng từ 01/7/2026: gán mã định mức Thông tư 38/2026, tính nhân công & ca máy theo Thông tư 37/2026, nội suy Bảng 3.3 và lập Bảng tổng hợp kinh phí chuẩn Bảng 3.8 Thông tư 36/2026.",
        "read_time": "12 phút đọc",
        "content_html": """
<p class="lead">Từ ngày <strong>01/07/2026</strong>, hệ thống văn bản quản lý chi phí đầu tư xây dựng mới gồm <strong>Nghị định 206/2026/NĐ-CP</strong> và bộ ba <strong>Thông tư 36, 37, 38/2026/TT-BXD</strong> chính thức có hiệu lực, thay thế toàn bộ Nghị định 10/2021/NĐ-CP và Thông tư 11, 12, 13/2021/TT-BXD. Bài viết này hệ thống hóa đầy đủ 5 bước lập dự toán xây dựng từ bảng tiên lượng khối lượng đến bảng tổng hợp chi phí theo đúng <strong>Bảng 3.8 Phụ lục III Thông tư 36/2026/TT-BXD</strong>.</p>

<h2>1. Cấu trúc 3 Thông tư mới cần nắm chắc</h2>
<table class="dt-table">
  <thead>
    <tr><th>Văn bản hiệu lực từ 01/7/2026</th><th>Thay thế văn bản cũ</th><th>Phạm vi áp dụng trực tiếp khi lập dự toán</th></tr>
  </thead>
  <tbody>
    <tr><td><strong>Nghị định 206/2026/NĐ-CP</strong></td><td>NĐ 10/2021/NĐ-CP</td><td>Khung pháp lý quản lý Tổng mức đầu tư, Dự toán xây dựng, Định mức, Giá xây dựng và Thanh quyết toán.</td></tr>
    <tr><td><strong>Thông tư 36/2026/TT-BXD</strong></td><td>TT 11/2021/TT-BXD &amp; TT 14/2023</td><td>Phương pháp xác định chi phí xây dựng, tỷ lệ Chi phí chung (Bảng 3.3), Chi phí không xác định KL (Bảng 3.5), Thu nhập chịu thuế tính trước (Bảng 3.6), Nhà tạm LT (Bảng 3.7) và Tổng hợp chi phí (Bảng 3.8).</td></tr>
    <tr><td><strong>Thông tư 37/2026/TT-BXD</strong></td><td>TT 13/2021/TT-BXD</td><td>Phương pháp xác định đơn giá nhân công (11 nhóm, bậc 3/7–7/7 theo Phụ lục III) và giá ca máy, thiết bị thi công (Phụ lục IV).</td></tr>
    <tr><td><strong>Thông tư 38/2026/TT-BXD</strong></td><td>TT 12/2021/TT-BXD &amp; TT 09/2024</td><td>Ban hành hệ thống định mức dự toán xây dựng (xây dựng, lắp đặt, khảo sát, sửa chữa, thí nghiệm và vận chuyển Chương AM).</td></tr>
  </tbody>
</table>

<h2>2. Điểm thay đổi CỐT LÕI tại Bảng 3.8 Thông tư 36/2026/TT-BXD</h2>
<div class="dt-callout dt-callout-warn">
  <strong>Lưu ý quan trọng khi thẩm tra dự toán từ 01/07/2026:</strong>
  Theo Bảng 3.8 Phụ lục III Thông tư 36/2026/TT-BXD, <strong>Chi phí nhà tạm để ở và điều hành thi công (LT)</strong> được <strong>TÁCH RIÊNG</strong> khỏi Chi phí gián tiếp (GT) và <strong>KHÔNG gộp vào cơ sở tính Thu nhập chịu thuế tính trước (TL)</strong>. LT được tính trên Chi phí xây dựng trước thuế công trình chính (G<sub>XDTT</sub>) và có dòng thuế GTGT tách riêng.
</div>

<table class="dt-table">
  <thead>
    <tr><th>STT</th><th>Khoản mục chi phí (Bảng 3.8 TT 36/2026)</th><th>Ký hiệu</th><th>Công thức tính chuẩn 2026</th></tr>
  </thead>
  <tbody>
    <tr><td>I</td><td><strong>Chi phí trực tiếp</strong></td><td><code>T</code></td><td><code>T = VL + NC + M</code> (từ bảng Tiên lượng &amp; Chiết tính đơn giá)</td></tr>
    <tr><td>II</td><td><strong>Chi phí gián tiếp</strong></td><td><code>GT</code></td><td><code>GT = C + TT</code></td></tr>
    <tr><td>II.1</td><td>Chi phí chung (nội suy tuyến tính 8 mốc Bảng 3.3; ×1,1 nếu vùng núi/hải đảo)</td><td><code>C</code></td><td><code>C = T × tỷ lệ C%</code></td></tr>
    <tr><td>II.2</td><td>Chi phí một số công việc không xác định khối lượng từ thiết kế (Bảng 3.5)</td><td><code>TT</code></td><td><code>TT = T × tỷ lệ TT%</code> (Giao thông: 2,0%; Hầm: 6,5%; Dân dụng: 2,5%)</td></tr>
    <tr><td>III</td><td><strong>Thu nhập chịu thuế tính trước</strong> (Bảng 3.6)</td><td><code>TL</code></td><td><code>TL = (T + GT) × tỷ lệ TL%</code> (Giao thông &amp; Công nghiệp: 6,0%; Dân dụng &amp; HTKT: 5,5%)</td></tr>
    <tr><td></td><td><strong>Chi phí xây dựng trước thuế (phần công trình chính)</strong></td><td><code>G<sub>XDTT</sub></code></td><td><code>G<sub>XDTT</sub> = T + GT + TL</code></td></tr>
    <tr><td>IV</td><td><strong>Thuế giá trị gia tăng (phần công trình chính)</strong></td><td><code>GTGT</code></td><td><code>GTGT = G<sub>XDTT</sub> × VAT%</code> (8% đến hết 31/12/2026; 10% từ 01/01/2027)</td></tr>
    <tr><td></td><td><strong>Chi phí xây dựng sau thuế (phần công trình chính)</strong></td><td><code>G<sub>XDST</sub></code></td><td><code>G<sub>XDST</sub> = G<sub>XDTT</sub> + GTGT</code></td></tr>
    <tr><td>V</td><td><strong>Chi phí nhà tạm để ở và điều hành thi công</strong> (Bảng 3.7)</td><td><code>LT</code></td><td><code>LT<sub>TT</sub> = G<sub>XDTT</sub> × LT%</code>; <code>LT<sub>VAT</sub> = LT<sub>TT</sub> × VAT%</code>; <code>LT = LT<sub>TT</sub> + LT<sub>VAT</sub></code></td></tr>
    <tr><td><strong>TỔNG</strong></td><td><strong>Tổng chi phí xây dựng sau thuế</strong></td><td><code>G<sub>XD</sub></code></td><td><code>G<sub>XD</sub> = G<sub>XDST</sub> + LT</code></td></tr>
  </tbody>
</table>

<h2>3. Quy trình 5 bước lập dự toán thực chiến cho công trình Cầu Đường</h2>
<ol>
  <li><strong>Bước 1 — Chuẩn hóa bảng khối lượng (BOQ):</strong> Bóc tách rõ ràng theo từng hạng mục (Phần đường, Phần cầu, Thoát nước &amp; đất yếu, An toàn giao thông) với đơn vị đo khớp định mức (100m³, 100m², m³, tấn, md).</li>
  <li><strong>Bước 2 — Ánh xạ mã hiệu định mức TT 38/2026:</strong> Gán mã chương AA, AB, AC, AD, AF, AG, AL, AM. Kiểm tra hệ số chia (<code>denominator = 100</code> hoặc <code>1</code>) tránh nhầm 100 lần khối lượng.</li>
  <li><strong>Bước 3 — Xác định giá VL – NC – M theo 34 Tỉnh/Thành mới:</strong> Áp Thông báo giá vật liệu Sở Xây dựng (tách VAT nếu báo giá đã gồm VAT), tính cước vận chuyển ô tô Chương AM, áp đơn giá Nhân công 11 nhóm theo NĐ 293/2025 (2026) và giá Ca máy TT 37/2026 theo giá nhiên liệu vùng 1/vùng 2.</li>
  <li><strong>Bước 4 — Chiết tính đơn giá &amp; Chênh lệch vật tư:</strong> Lập bảng phân tích vật tư và bảng tổng hợp chênh lệch VL/NC/M so với đơn giá địa phương (nếu áp dụng phương pháp bù giá) hoặc tính trực tiếp theo giá thời điểm.</li>
  <li><strong>Bước 5 — Tổng hợp kinh phí &amp; Kiểm toán chéo:</strong> Nội suy tự động Bảng 3.3 &amp; Bảng 3.7, kiểm tra tỷ trọng VL/NC/M, kiểm tra công thức Excel sống trước khi phát hành hồ sơ thẩm tra.</li>
</ol>
""",
    },
    {
        "slug": "bim-bat-buoc-tu-01-7-2026",
        "category": "van-ban-quy-dinh",
        "day": "21",
        "month": "Th9",
        "date_iso": "2026-09-21",
        "diagram": "bim",
        "badge": "VĂN BẢN QUY ĐỊNH",
        "title": "BIM bắt buộc từ 01/7/2026: ai phải áp dụng, phải nộp gì và mức xử phạt khi không thực hiện",
        "excerpt": "Từ 01/07/2026, mọi công trình xây dựng mới từ cấp II trở lên thuộc dự án sử dụng vốn đầu tư công, vốn nhà nước ngoài đầu tư công và PPP bắt buộc phải áp dụng mô hình thông tin công trình (BIM).",
        "read_time": "9 phút đọc",
        "content_html": """
<p class="lead">Theo lộ trình áp dụng Mô hình thông tin công trình (BIM) quy định tại <strong>Quyết định 258/QĐ-TTg</strong> và được luật hóa đồng bộ trong <strong>Nghị định 206/2026/NĐ-CP</strong>, giai đoạn 2 bắt đầu từ <strong>01/07/2026</strong> mở rộng phạm vi áp dụng BIM bắt buộc xuống toàn bộ công trình từ <strong>cấp II trở lên</strong>.</p>

<h2>1. Đối tượng bắt buộc áp dụng BIM từ 01/07/2026</h2>
<ul>
  <li><strong>Dự án vốn đầu tư công, vốn nhà nước ngoài đầu tư công và PPP:</strong> Bắt buộc với công trình xây dựng mới từ <strong>cấp II trở lên</strong> (bao gồm hầu hết cầu đường bộ, đường cao tốc, quốc lộ, tỉnh lộ cấp II, nút giao khác mức, công trình dân dụng và hạ tầng kỹ thuật cấp II).</li>
  <li><strong>Dự án sử dụng vốn khác (tư nhân):</strong> Khuyến khích áp dụng sớm; bắt buộc nộp tệp BIM khi thẩm định Báo cáo nghiên cứu khả thi và thiết kế xây dựng triển khai sau thiết kế cơ sở đối với công trình cấp đặc biệt, cấp I và công trình ảnh hưởng lớn đến an toàn cộng đồng.</li>
</ul>

<h2>2. Hồ sơ BIM bắt buộc phải nộp khi thẩm định</h2>
<table class="dt-table">
  <thead>
    <tr><th>Giai đoạn dự án</th><th>Thành phần hồ sơ BIM cần nộp</th><th>Định dạng chuẩn</th></tr>
  </thead>
  <tbody>
    <tr><td>Báo cáo nghiên cứu khả thi (BCNCKT)</td><td>Mô hình BIM kiến trúc/kết cấu/hạ tầng cấp độ phát triển LOD 200–300, bảng trích xuất khối lượng sơ bộ.</td><td>File gốc (.rvt/.dwg) + định dạng mở <strong>IFC 4.0 / IFC 4.3</strong></td></tr>
    <tr><td>Thiết kế kỹ thuật / Thiết kế BVTC</td><td>Mô hình BIM chi tiết LOD 300–350, báo cáo kiểm tra xung đột (Clash Detection), bảng khối lượng bóc tách liên kết từ mô hình BIM sang Dự toán.</td><td><strong>IFC</strong> + Báo cáo BCF + Bảng BOQ/Dự toán Excel công thức sống</td></tr>
    <tr><td>Hoàn công &amp; Quản lý vận hành</td><td>Mô hình BIM hoàn công (As-built LOD 400–500) phục vụ quản lý tài sản kết cấu hạ tầng giao thông.</td><td>IFC + Hồ sơ hoàn công số</td></tr>
  </tbody>
</table>

<h2>3. Chi phí áp dụng BIM trong Tổng mức đầu tư &amp; Dự toán</h2>
<p>Theo Thông tư 36/2026/TT-BXD, chi phí áp dụng BIM được tính bổ sung trong khoản mục <strong>Chi phí tư vấn đầu tư xây dựng</strong> (không nằm trong chi phí thiết kế thông thường) với định mức tối đa không quá <strong>50% chi phí thiết kế</strong> tùy mức độ phức tạp, hoặc lập dự toán chi tiết theo hướng dẫn của Bộ Xây dựng.</p>

<h2>4. Mức xử phạt hành chính nếu không áp dụng BIM</h2>
<div class="dt-callout dt-callout-warn">
  Chủ đầu tư hoặc tổ chức tư vấn thuộc diện bắt buộc nhưng không tổ chức lập/nộp tệp dữ liệu BIM khi thẩm định hồ sơ thiết kế có thể bị cơ quan chuyên môn về xây dựng <strong>từ chối tiếp nhận hồ sơ thẩm định</strong> và chịu mức phạt hành chính từ <strong>30 – 40 triệu đồng</strong> đối với tổ chức theo Nghị định xử phạt vi phạm hành chính trong hoạt động xây dựng.
</div>
""",
    },
    {
        "slug": "van-ban-quan-ly-chi-phi-xay-dung-moi-01-7-2026",
        "category": "van-ban-quy-dinh",
        "day": "21",
        "month": "Th8",
        "date_iso": "2026-08-21",
        "diagram": "compare",
        "badge": "BẢNG ĐỐI CHIẾU PHÁP LÝ",
        "title": "Hệ thống văn bản quản lý chi phí xây dựng mới từ 01/7/2026: Bảng đối chiếu đầy đủ",
        "excerpt": "Tổng hợp trọn bộ Nghị định 206/2026/NĐ-CP, TT 36, TT 37 và TT 38/2026/TT-BXD thay thế NĐ 10/2021 cùng TT 11, 12, 13/2021 — kèm những điểm sửa đổi quan trọng nhất cho kỹ sư dự toán.",
        "read_time": "10 phút đọc",
        "content_html": """
<p class="lead">Hệ thống văn bản quản lý chi phí xây dựng giai đoạn 2021–2025 đã bộc lộ nhiều điểm bất cập sau khi cả nước sắp xếp lại địa giới hành chính còn <strong>34 Tỉnh/Thành phố (NQ 202/2025/QH15)</strong> và điều chỉnh mức lương tối thiểu vùng 2026. Bộ khung văn bản mới có hiệu lực từ <strong>01/07/2026</strong> giải quyết đồng bộ toàn bộ các vấn đề này.</p>

<h2>Bảng đối chiếu 6 thay đổi trọng yếu giữa khung 2021 và khung 2026</h2>
<table class="dt-table">
  <thead>
    <tr><th>Nội dung</th><th>Quy định cũ (2021–2025)</th><th>Quy định mới từ 01/07/2026</th></tr>
  </thead>
  <tbody>
    <tr><td><strong>Địa bàn áp giá &amp; Vùng lương</strong></td><td>63 Tỉnh/Thành phố, phân vùng theo Quận/Huyện.</td><td><strong>34 Tỉnh/Thành phố mới</strong> (NQ 202/2025), phân vùng trực tiếp từ Tỉnh/TP → Phường/Xã (bỏ cấp Quận/Huyện).</td></tr>
    <tr><td><strong>Mốc nội suy Chi phí chung (Bảng 3.3)</strong></td><td>5 mốc: ≤15, ≤100, ≤500, ≤1000, &gt;1000 tỷ.</td><td><strong>8 mốc chi tiết hơn:</strong> ≤40, ≤60, ≤100, ≤300, ≤500, ≤750, ≤1000, &gt;1000 tỷ (TT 36/2026).</td></tr>
    <tr><td><strong>Chi phí nhà tạm (LT)</strong></td><td>Gộp vào Chi phí gián tiếp GT = C + LT + TT, nên tính chồng Thu nhập chịu thuế TL trên cả LT.</td><td><strong>Tách riêng hoàn toàn khỏi GT</strong> (Bảng 3.8 TT 36/2026): GT = C + TT; LT tính trên G<sub>XDTT</sub> và có VAT riêng.</td></tr>
    <tr><td><strong>Lương tối thiểu vùng</strong></td><td>NĐ 74/2024/NĐ-CP (V1: 4,96tr; V2: 4,41tr; V3: 3,86tr; V4: 3,45tr).</td><td><strong>NĐ 293/2025/NĐ-CP (2026):</strong> V1: 5,31tr · V2: 4,73tr · V3: 4,14tr · V4: 3,70tr.<br><strong>NĐ 399/2026/NĐ-CP (2027):</strong> V1: 5,70tr · V2: 5,08tr · V3: 4,45tr · V4: 4,04tr.</td></tr>
    <tr><td><strong>Định mức xây dựng</strong></td><td>TT 12/2021/TT-BXD + TT 09/2024 sửa đổi rải rác.</td><td>Hợp nhất và bổ sung mới vào <strong>TT 38/2026/TT-BXD</strong> (cập nhật định mức cầu đường cao tốc, hầm, cọc khoan nhồi, vận chuyển Chương AM).</td></tr>
    <tr><td><strong>Thuế GTGT (VAT)</strong></td><td>Thay đổi theo từng Nghị quyết 6 tháng.</td><td><strong>8%</strong> đến hết 31/12/2026; tự động chuyển <strong>10%</strong> từ 01/01/2027 theo ngày lập dự toán.</td></tr>
  </tbody>
</table>
""",
    },
    {
        "slug": "quy-trinh-quan-ly-chi-phi-nghi-dinh-206-2026",
        "category": "van-ban-quy-dinh",
        "day": "28",
        "month": "Th11",
        "date_iso": "2026-11-28",
        "diagram": "steps",
        "badge": "NGHỊ ĐỊNH 206/2026/NĐ-CP",
        "title": "Quy trình quản lý chi phí đầu tư xây dựng theo Nghị định 206/2026/NĐ-CP",
        "excerpt": "Sơ đồ đầy đủ vòng đời quản lý chi phí từ Sơ bộ Tổng mức đầu tư, Tổng mức đầu tư, Dự toán xây dựng, Giá gói thầu đến Quản lý hợp đồng và Quyết toán vốn đầu tư hoàn thành.",
        "read_time": "8 phút đọc",
        "content_html": """
<p class="lead">Nghị định <strong>206/2026/NĐ-CP</strong> quy định rõ trách nhiệm của Chủ đầu tư, Tư vấn lập dự toán, Tư vấn thẩm tra và Cơ quan chuyên môn về xây dựng trong suốt 5 giai đoạn của dự án đầu tư xây dựng.</p>

<h2>Chuỗi kiểm soát chi phí 5 giai đoạn theo NĐ 206/2026/NĐ-CP</h2>
<ol>
  <li><strong>Sơ bộ Tổng mức đầu tư (Báo cáo nghiên cứu tiền khả thi):</strong> Xác định theo suất vốn đầu tư xây dựng công trình do Bộ Xây dựng công bố hoặc dữ liệu chi phí công trình tương tự đã quy đổi về mặt bằng giá 2026.</li>
  <li><strong>Tổng mức đầu tư xây dựng (Báo cáo nghiên cứu khả thi):</strong> Gồm 7 khoản mục (Chi phí bồi thường GPMB, Chi phí xây dựng, Chi phí thiết bị, Chi phí quản lý dự án, Chi phí tư vấn ĐTXD, Chi phí khác, Chi phí dự phòng).</li>
  <li><strong>Dự toán xây dựng công trình (Thiết kế triển khai sau TKCS):</strong> Lập chi tiết từ khối lượng bóc tách thiết kế bản vẽ thi công × đơn giá xây dựng chuẩn TT 36/37/38/2026. Tổng dự toán công trình không được vượt Tổng mức đầu tư đã phê duyệt (trừ trường hợp được phép điều chỉnh).</li>
  <li><strong>Dự toán gói thầu &amp; Giá hợp đồng:</strong> Cập nhật đơn giá sát thời điểm phát hành HSMT (trong vòng 28 ngày trước ngày đóng thầu), tách rõ chi phí dự phòng cho yếu tố khối lượng phát sinh và trượt giá.</li>
  <li><strong>Thanh toán &amp; Quyết toán vốn đầu tư:</strong> Đối chiếu khối lượng nghiệm thu thực tế tại hiện trường với BOQ hợp đồng và nhật ký kiểm toán thay đổi thiết kế.</li>
</ol>
""",
    },
    {
        "slug": "thong-tu-11-2021-va-quy-dinh-chuyen-tiep-2026",
        "category": "van-ban-quy-dinh",
        "day": "05",
        "month": "Th11",
        "date_iso": "2026-11-05",
        "diagram": "archive",
        "badge": "XỬ LÝ CHUYỂN TIẾP",
        "title": "Thông tư 11/2021/TT-BXD và các văn bản sửa đổi 2021–2025 (hết hiệu lực từ 01/7/2026) & Điều khoản chuyển tiếp",
        "excerpt": "Hướng dẫn xử lý chuyển tiếp đối với các dự án đã phê duyệt trước ngày 01/07/2026 nhưng triển khai lập dự toán gói thầu, điều chỉnh dự toán hoặc thanh quyết toán sau thời điểm văn bản mới có hiệu lực.",
        "read_time": "7 phút đọc",
        "content_html": """
<p class="lead">Kể từ <strong>01/07/2026</strong>, Thông tư 11/2021/TT-BXD, Thông tư 12/2021/TT-BXD, Thông tư 13/2021/TT-BXD cùng các thông tư sửa đổi giai đoạn 2023–2024 chính thức hết hiệu lực. Tuy nhiên, rất nhiều dự án cầu đường đang thi công chuyển tiếp cần áp dụng đúng điều khoản chuyển tiếp.</p>

<h2>3 nguyên tắc xử lý chuyển tiếp cần lưu ý</h2>
<ul>
  <li><strong>Trường hợp 1 — Dự án đã phê duyệt dự toán &amp; đã ký hợp đồng trước 01/7/2026:</strong> Tiếp tục thực hiện thanh toán, điều chỉnh giá hợp đồng theo đúng nội dung hợp đồng đã ký kết và pháp luật tại thời điểm ký hợp đồng.</li>
  <li><strong>Trường hợp 2 — Dự án đã phê duyệt TMĐT trước 01/7/2026 nhưng chưa lập/phê duyệt Dự toán xây dựng:</strong> Thực hiện lập và thẩm định dự toán theo hệ thống định mức và phương pháp mới tại <strong>Thông tư 36, 37, 38/2026/TT-BXD</strong>.</li>
  <li><strong>Trường hợp 3 — Điều chỉnh dự toán do thay đổi thiết kế sau 01/7/2026:</strong> Phần khối lượng phát sinh ngoài hợp đồng hoặc bổ sung hạng mục mới lập đơn giá theo Thông tư 36/37/38/2026 và thông báo giá địa phương tại thời điểm điều chỉnh.</li>
</ul>
""",
    },

    # =========================================================================
    # 2. ĐỊNH MỨC (3 bài)
    # =========================================================================
    {
        "slug": "tong-hop-dinh-muc-xay-dung-viet-nam-2026-2027",
        "category": "dinh-muc",
        "day": "14",
        "month": "Th12",
        "date_iso": "2026-12-14",
        "diagram": "norm",
        "badge": "THÔNG TƯ 38/2026/TT-BXD",
        "title": "Tổng hợp hệ thống định mức dự toán xây dựng tại Việt Nam mới nhất 2026–2027",
        "excerpt": "Danh mục đầy đủ các chương định mức xây dựng công trình theo Thông tư 38/2026/TT-BXD: AA, AB, AC, AD, AF, AG, AL, AM — phục vụ tra cứu nhanh cho công trình giao thông cầu đường và dân dụng.",
        "read_time": "9 phút đọc",
        "content_html": """
<p class="lead">Hệ thống định mức dự toán xây dựng ban hành kèm theo <strong>Thông tư 38/2026/TT-BXD</strong> hợp nhất toàn bộ các phần định mức xây dựng, lắp đặt, khảo sát, sửa chữa và thí nghiệm vật liệu vào một hệ thống mã hiệu thống nhất.</p>

<h2>Danh mục các chương định mức trọng tâm cho công trình Cầu Đường</h2>
<table class="dt-table">
  <thead>
    <tr><th>Mã chương</th><th>Nhóm công tác xây dựng</th><th>Đơn vị phổ biến</th><th>Ứng dụng cầu đường</th></tr>
  </thead>
  <tbody>
    <tr><td><code>AA</code></td><td>Công tác chuẩn bị mặt bằng, phát quang, phá dỡ kết cấu</td><td>100m², 1m³</td><td>Dọn dẹp mặt bằng tuyến, phá dỡ mặt đường/cầu cũ</td></tr>
    <tr><td><code>AB</code></td><td>Công tác đào, đắp đất, đá, cát công trình</td><td>100m³</td><td>Đào nền đường, phá đá nổ mìn, đắp nền K95/K98, đào hố móng</td></tr>
    <tr><td><code>AC</code></td><td>Công tác đóng cọc, ép cọc, khoan cọc nhồi, xử lý đất yếu</td><td>100m, 1m</td><td>Cọc khoan nhồi D1000–D2000, bấc thấm PVD, cọc xi măng đất</td></tr>
    <tr><td><code>AD</code></td><td>Công tác làm mặt đường &amp; An toàn giao thông</td><td>100m², 100m³</td><td>Cấp phối đá dăm loại 1/2, rải thảm BTN C12.5/C19, hộ lan, sơn kẻ đường</td></tr>
    <tr><td><code>AF</code></td><td>Công tác bê tông tại chỗ &amp; bê tông đúc sẵn, ván khuôn, cốt thép</td><td>1m³, 100m², 1 tấn</td><td>Bệ trụ, thân trụ, xà mũ, mố cầu, bản mặt cầu, dầm Super-T / dầm I</td></tr>
    <tr><td><code>AG</code></td><td>Công tác lắp dựng kết cấu bê tông đúc sẵn &amp; kết cấu thép</td><td>1 cấu kiện, 1 tấn</td><td>Lao lắp dầm cầu, lắp đặt khe co giãn, gối cầu cao su bản thép</td></tr>
    <tr><td><code>AL</code></td><td>Công tác thoát nước, cống hộp, tường chắn, gia cố taluy</td><td>1m, 1m³</td><td>Cống tròn/hộp BTCT, rãnh thoát nước, gia cố mái taluy, rọ đá</td></tr>
    <tr><td><code>AM</code></td><td>Công tác bốc xếp, vận chuyển đất đá, vật liệu bằng ô tô</td><td>100m³, 1 tấn</td><td>Điều phối đất dọc tuyến, vận chuyển đất đổ bãi thải, chở vật liệu từ mỏ</td></tr>
  </tbody>
</table>
<p>Anh có thể tra cứu trực tiếp toàn bộ mã hiệu và bảng hao phí VL – NC – Máy tại công cụ <a href="/tra-dinh-muc"><strong>Tra định mức online TT 38/2026</strong></a>.</p>
""",
    },
    {
        "slug": "huong-dan-tra-dinh-muc-xay-dung-online",
        "category": "dinh-muc",
        "day": "22",
        "month": "Th9",
        "date_iso": "2026-09-22",
        "diagram": "search",
        "badge": "HƯỚNG DẪN TRA CỨU",
        "title": "Hướng dẫn tra định mức xây dựng online: từ mã hiệu đến bảng tổng hợp vật tư",
        "excerpt": "Cách tra cứu nhanh mã hiệu định mức Thông tư 38/2026 theo từ khóa hoặc mã chương, kiểm tra hệ số chia đơn vị (100m³/100m²/1m³) và quy đổi hao phí vật liệu – nhân công – ca máy.",
        "read_time": "6 phút đọc",
        "content_html": """
<p class="lead">Khi tra định mức dự toán, sai sót phổ biến nhất không phải là chọn sai chương mà là <strong>nhầm hệ số chia đơn vị tính</strong> (ví dụ khối lượng bóc tách theo <code>m³</code> nhưng định mức ban hành cho <code>100m³</code>) hoặc bỏ sót vật liệu phụ trong thành phần hao phí.</p>

<h2>4 bước tra định mức chuẩn xác không sai số</h2>
<ol>
  <li><strong>Tìm theo mã chương hoặc từ khóa kỹ thuật:</strong> Ví dụ gõ <code>AB.11</code> cho đào nền đường, <code>AD.23</code> cho bê tông nhựa nóng, <code>AF.22</code> cho bê tông thân trụ cầu.</li>
  <li><strong>Kiểm tra đơn vị tính &amp; hệ số chia:</strong> Nếu bảng BOQ ghi <code>1,250 m³</code> và định mức có đơn vị <code>100m³</code> (hệ số chia = 100), khối lượng đưa vào chiết tính phải là <code>12.50</code> (đơn vị 100m³).</li>
  <li><strong>Đọc kỹ thành phần hao phí VL – NC – Máy:</strong> Phân biệt rõ định mức bê tông thương phẩm (không có máy trộn tại chỗ, có máy bơm/cần cẩu) với bê tông trộn tại hiện trường.</li>
  <li><strong>Kiểm tra mã cấp phối &amp; loại đá/xi măng:</strong> Xác nhận đúng mác bê tông (M200, M250, M300, M350, M400), cỡ đá (1x2, 2x4, 4x6) và loại xi măng (PCB30, PCB40) trước khi gán giá vật liệu.</li>
</ol>
<p><a class="btn btn-primary btn-sm" href="/tra-dinh-muc">Mở công cụ Tra định mức online ngay →</a></p>
""",
    },
    {
        "slug": "dinh-muc-van-chuyen-chuong-am-tt38-2026",
        "category": "dinh-muc",
        "day": "18",
        "month": "Th10",
        "date_iso": "2026-10-18",
        "diagram": "truck",
        "badge": "CHƯƠNG AM · VẬN CHUYỂN",
        "title": "Định mức vận chuyển đất đá, vật liệu bằng ô tô (Chương AM — TT 38/2026/TT-BXD) & Hệ số loại đường",
        "excerpt": "Hướng dẫn áp dụng đúng cự ly vận chuyển 1km đầu, tiếp ≤10km và trên 10km, cách tính hệ số chuyển đổi theo 5 loại đường và lựa chọn tải trọng xe tự đổ 7 tấn, 10 tấn, 12 tấn, 27 tấn.",
        "read_time": "8 phút đọc",
        "content_html": """
<p class="lead">Trong dự toán cầu đường, chi phí vận chuyển đất đào đổ bãi thải, đất đắp lấy từ mỏ và vật liệu rời (cát, đá dăm, cấp phối) chiếm tới <strong>15–30% chi phí xây dựng</strong>. Tính đúng cước vận chuyển theo <strong>Chương AM Thông tư 38/2026/TT-BXD</strong> là yếu tố quyết định khi bảo vệ dự toán trước cơ quan thẩm tra.</p>

<h2>Hệ số quy đổi theo 5 loại đường vận chuyển (Chương AM)</h2>
<table class="dt-table">
  <thead>
    <tr><th>Loại đường</th><th>Đặc điểm mặt đường &amp; địa hình</th><th>Hệ số quy đổi</th></tr>
  </thead>
  <tbody>
    <tr><td><strong>Đường loại 1</strong></td><td>Mặt đường bê tông nhựa / BTXM bằng phẳng, độ dốc dọc nhỏ</td><td><code>1.00</code></td></tr>
    <tr><td><strong>Đường loại 2</strong></td><td>Mặt đường nhựa/bê tông khá tốt, lưu thông ổn định</td><td><code>1.25</code></td></tr>
    <tr><td><strong>Đường loại 3</strong></td><td>Đường cấp phối đá dăm, mặt đường trung bình, đèo dốc nhẹ</td><td><code>1.55</code></td></tr>
    <tr><td><strong>Đường loại 4</strong></td><td>Đường đất, đường công vụ thi công vùng đồi núi</td><td><code>1.95</code></td></tr>
    <tr><td><strong>Đường loại 5</strong></td><td>Đường xấu, đèo dốc lớn &gt; 8%, nhiều cua gấp</td><td><code>2.45</code></td></tr>
  </tbody>
</table>

<h2>Nguyên tắc phân đoạn cự ly vận chuyển</h2>
<ul>
  <li><strong>1 km đầu tiên:</strong> Áp mã định mức vận chuyển phạm vi ≤ 1km (đã bao gồm thời gian chờ xúc, quay đầu, đổ ben).</li>
  <li><strong>Từ km thứ 2 đến km thứ 10:</strong> Nhân số km tiếp theo với định mức vận chuyển 1km tiếp theo trong phạm vi ≤ 10km.</li>
  <li><strong>Trên 10 km:</strong> Nhân phần cự ly vượt quá 10km với định mức 1km tiếp theo ngoài phạm vi 10km (hệ số tiêu hao thấp hơn do xe chạy ổn định tốc độ cao).</li>
</ul>
""",
    },

    # =========================================================================
    # 3. ĐƠN GIÁ (4 bài)
    # =========================================================================
    {
        "slug": "don-gia-34-tinh-thanh-moi-nq-202-2025",
        "category": "don-gia",
        "day": "16",
        "month": "Th12",
        "date_iso": "2026-12-16",
        "diagram": "map",
        "badge": "34 TỈNH/THÀNH MỚI",
        "title": "Tổng hợp Đơn giá xây dựng 34 Tỉnh/Thành phố mới sau sáp nhập (Nghị quyết 202/2025/QH15)",
        "excerpt": "Hướng dẫn ánh xạ địa bàn từ 63 tỉnh cũ sang 34 Tỉnh/Thành mới, cách áp vùng lương tối thiểu theo cấp Phường/Xã (bỏ cấp Quận/Huyện) và nguồn cập nhật thông báo giá Sở Xây dựng.",
        "read_time": "10 phút đọc",
        "content_html": """
<p class="lead">Theo <strong>Nghị quyết 202/2025/QH15</strong> của Quốc hội, Việt Nam chính thức tổ chức lại đơn vị hành chính cấp tỉnh còn <strong>34 Tỉnh/Thành phố trực thuộc Trung ương</strong> (6 Thành phố trực thuộc TW và 28 Tỉnh), đồng thời bỏ cấp Quận/Huyện. Điều này làm thay đổi hoàn toàn cách chọn bộ đơn giá và vùng lương khi lập dự toán xây dựng năm 2026–2027.</p>

<h2>Điểm mới khi chọn địa phương &amp; vùng lương trong Dự toán 2026</h2>
<ul>
  <li><strong>Ánh xạ địa bàn sáp nhập:</strong> Ví dụ công trình tại Bình Dương hoặc Bà Rịa – Vũng Tàu (cũ) nay chọn <strong>Thành phố Hồ Chí Minh (VN-HCM)</strong>; Quảng Nam (cũ) chọn <strong>Thành phố Đà Nẵng (VN-DN)</strong>; Đắk Nông &amp; Bình Thuận (cũ) chọn <strong>Tỉnh Lâm Đồng (VN-LD)</strong>.</li>
  <li><strong>Phân vùng lương trực tiếp tới Phường/Xã:</strong> Không còn tra theo tên Quận/Huyện cũ; mỗi Tỉnh/Thành mới gồm 2–3 vùng lương tương ứng danh mục Phường/Xã ban hành kèm NĐ 293/2025/NĐ-CP.</li>
  <li><strong>Vùng giá xăng dầu:</strong> Các tỉnh miền núi, Tây Nguyên, vùng sâu (Lâm Đồng, Gia Lai, Đắk Lắk, Lào Cai, Điện Biên, Sơn La, Cà Mau...) áp <strong>Vùng giá xăng dầu 2</strong> (+2% so với Vùng 1) khi tính giá ca máy TT 37/2026.</li>
</ul>
<p>Tra cứu đầy đủ bảng 34 Tỉnh/Thành và mức lương tối thiểu vùng 2026/2027 ngay tại <a href="/tra-dinh-muc#tab-provinces"><strong>Bảng tra cứu 34 Tỉnh/Thành online</strong></a>.</p>
""",
    },
    {
        "slug": "don-gia-nhan-cong-ca-may-tt37-2026-nd293",
        "category": "don-gia",
        "day": "10",
        "month": "Th12",
        "date_iso": "2026-12-10",
        "diagram": "wage",
        "badge": "TT 37/2026 & NĐ 293/2025",
        "title": "Đơn giá Nhân công (11 nhóm) & Giá Ca máy theo Thông tư 37/2026/TT-BXD và Lương vùng 2026–2027",
        "excerpt": "Chi tiết khung lương tối thiểu vùng 2026 (NĐ 293/2025) và 2027 (NĐ 399/2026), bảng hệ số 11 nhóm nhân công xây dựng, hệ số bậc thợ 3/7–7/7 và công thức tính 5 khoản mục giá ca máy.",
        "read_time": "9 phút đọc",
        "content_html": """
<p class="lead"><strong>Thông tư 37/2026/TT-BXD</strong> quy định phương pháp xác định đơn giá nhân công xây dựng theo <strong>11 nhóm công việc</strong> và công thức xác định giá ca máy thi công theo 5 khoản mục chi phí.</p>

<h2>1. Khung Lương tối thiểu vùng 2026 &amp; 2027</h2>
<table class="dt-table">
  <thead>
    <tr><th>Vùng lương</th><th>Năm 2026 (NĐ 293/2025/NĐ-CP)</th><th>Từ 01/01/2027 (NĐ 399/2026/NĐ-CP)</th><th>Mức tăng</th></tr>
  </thead>
  <tbody>
    <tr><td><strong>Vùng I</strong></td><td class="mono">5.310.000 đ/tháng</td><td class="mono">5.700.000 đ/tháng</td><td>+7,34%</td></tr>
    <tr><td><strong>Vùng II</strong></td><td class="mono">4.730.000 đ/tháng</td><td class="mono">5.080.000 đ/tháng</td><td>+7,40%</td></tr>
    <tr><td><strong>Vùng III</strong></td><td class="mono">4.140.000 đ/tháng</td><td class="mono">4.450.000 đ/tháng</td><td>+7,49%</td></tr>
    <tr><td><strong>Vùng IV</strong></td><td class="mono">3.700.000 đ/tháng</td><td class="mono">4.040.000 đ/tháng</td><td>+9,19%</td></tr>
  </tbody>
</table>

<h2>2. Công thức tính Giá ca máy chuẩn Phụ lục IV — TT 37/2026/TT-BXD</h2>
<div class="dt-formula">C<sub>CM</sub> = C<sub>KH</sub> + C<sub>SC</sub> + C<sub>NL</sub> + C<sub>TL</sub> + C<sub>CPK</sub></div>
<ul>
  <li><strong>Khấu hao (C<sub>KH</sub>):</strong> <code>[(Nguyên giá - Giá trị thu hồi) × Tỷ lệ khấu hao] / Số ca năm</code>. Giá trị thu hồi bằng <strong>10%</strong> nếu nguyên giá máy ≥ 30 triệu đồng, ngược lại 0%.</li>
  <li><strong>Sửa chữa (C<sub>SC</sub>):</strong> <code>(Nguyên giá × Tỷ lệ sửa chữa) / Số ca năm</code>.</li>
  <li><strong>Nhiên liệu, năng lượng (C<sub>NL</sub>):</strong> <code>Định mức nhiên liệu × Giá xăng/dầu Diesel/điện (chưa VAT) × Hệ số nhiên liệu phụ (K<sub>p</sub>)</code>.</li>
  <li><strong>Tiền lương thợ điều khiển (C<sub>TL</sub>):</strong> Số thợ điều khiển × Đơn giá ngày công Nhóm 7 (vận hành máy) / Nhóm 8 (lái xe) theo bậc thợ quy định.</li>
  <li><strong>Chi phí khác (C<sub>CPK</sub>):</strong> <code>(Nguyên giá × Tỷ lệ chi phí khác) / Số ca năm</code> (bảo hiểm, đăng kiểm, di chuyển nội bộ công trường).</li>
</ul>
""",
    },
    {
        "slug": "tong-hop-don-gia-ha-noi-2026-2027",
        "category": "don-gia",
        "day": "05",
        "month": "Th11",
        "date_iso": "2026-11-05",
        "diagram": "city",
        "badge": "ĐƠN GIÁ HÀ NỘI",
        "title": "Tổng hợp Đơn giá xây dựng Hà Nội mới nhất 2026–2027: nhân công, ca máy, vật liệu",
        "excerpt": "Hướng dẫn áp dụng đơn giá xây dựng trên địa bàn Thành phố Hà Nội (VN-HN — giữ nguyên địa giới), phân vùng lương Vùng I & Vùng II, giá ca máy và cách bù chênh lệch vật liệu theo thông báo giá Sở Xây dựng Hà Nội.",
        "read_time": "7 phút đọc",
        "content_html": """
<p class="lead">Thành phố Hà Nội (mã <code>VN-HN</code>) là một trong 6 địa phương giữ nguyên địa giới hành chính theo Nghị quyết 202/2025/QH15. Dự toán xây dựng tại Hà Nội giai đoạn 2026–2027 áp dụng theo khung giá vật liệu công bố định kỳ hàng quý của <strong>Sở Xây dựng Hà Nội</strong> kết hợp đơn giá nhân công &amp; ca máy theo <strong>TT 37/2026/TT-BXD</strong>.</p>

<h2>Phân vùng áp giá nhân công &amp; nhiên liệu tại Hà Nội</h2>
<ul>
  <li><strong>Vùng I (LTT 5.310.000 đ/tháng năm 2026):</strong> Toàn bộ các phường nội thành và khu vực đô thị trung tâm.</li>
  <li><strong>Vùng II (LTT 4.730.000 đ/tháng năm 2026):</strong> Các xã ngoại thành xa trung tâm theo danh mục phân vùng mới.</li>
  <li><strong>Giá nhiên liệu tính ca máy:</strong> Áp giá xăng dầu <strong>Vùng 1</strong> theo công bố của Petrolimex (loại trừ thuế GTGT trước khi đưa vào bảng tính ca máy).</li>
</ul>
""",
    },
    {
        "slug": "tong-hop-don-gia-tphcm-2026-2027",
        "category": "don-gia",
        "day": "05",
        "month": "Th11",
        "date_iso": "2026-11-05",
        "diagram": "city",
        "badge": "ĐƠN GIÁ TP.HCM MỚI",
        "title": "Tổng hợp Đơn giá xây dựng TP. Hồ Chí Minh (sau sáp nhập Bình Dương & BR-VT) năm 2026–2027",
        "excerpt": "Lưu ý quan trọng khi lập dự toán trên địa bàn Thành phố Hồ Chí Minh mới (VN-HCM): thống nhất bảng giá vật liệu khu vực Đông Nam Bộ, vùng lương I & II và cước vận chuyển vật liệu đường bộ/thủy.",
        "read_time": "7 phút đọc",
        "content_html": """
<p class="lead">Thành phố Hồ Chí Minh mới (mã <code>VN-HCM</code>) được hợp nhất từ <strong>TP.HCM + Bình Dương + Bà Rịa - Vũng Tàu</strong>, tạo thành siêu đô thị kinh tế – hạ tầng lớn nhất cả nước. Khi lập dự toán cầu đường tại địa bàn này, kỹ sư cần chú ý nguồn cung vật liệu cát/đá xây dựng từ khu vực Biên Hòa – Tân Uyên – Châu Đức để tính cự ly vận chuyển Chương AM chính xác.</p>

<h2>Các điểm cần lưu ý khi áp giá TP.HCM 2026–2027</h2>
<ul>
  <li><strong>Mặt bằng giá vật liệu:</strong> Hệ số mặt bằng giá vật liệu vùng bình quân cao hơn khoảng <strong>+4%</strong> so với chuẩn Bắc Bộ do chi phí logistics và nguồn cát san lấp.</li>
  <li><strong>Phân vùng lương:</strong> Hầu hết các phường nội đô và khu công nghiệp trọng điểm thuộc <strong>Vùng I</strong> (5.310.000 đ/tháng năm 2026); một số xã ven biển/ngoại thành áp <strong>Vùng II</strong>.</li>
  <li><strong>Thông báo giá vật liệu:</strong> Sử dụng Thông báo giá liên Sở Xây dựng – Tài chính công bố hàng tháng/quý và tách thuế VAT 8% (2026) trước khi đưa vào bảng chênh lệch vật tư.</li>
</ul>
""",
    },

    # =========================================================================
    # 4. THƯ VIỆN TÀI LIỆU (6 bài)
    # =========================================================================
    {
        "slug": "kiem-tra-va-bao-ve-khoi-luong-du-toan",
        "category": "thu-vien-tai-lieu",
        "day": "15",
        "month": "Th12",
        "date_iso": "2026-12-15",
        "diagram": "audit",
        "badge": "KIỂM TOÁN & THẨM TRA",
        "title": "Kiểm tra và bảo vệ khối lượng dự toán cầu đường: chỉ tiêu tự kiểm, đối chiếu chéo và giải trình khi thẩm tra",
        "excerpt": "Bộ chỉ tiêu tự kiểm định lượng (hàm lượng cốt thép kg/m³, tỷ lệ ván khuôn m²/m³, cân bằng đào – đắp điều phối) giúp kỹ sư QS phát hiện lỗi trước khi nộp hồ sơ thẩm tra.",
        "read_time": "11 phút đọc",
        "content_html": """
<p class="lead">Một hồ sơ dự toán bị thẩm tra cắt giảm mạnh thường không phải do áp sai phần mềm mà do <strong>thiếu công thức diễn giải truy xuất được nguồn gốc</strong> và <strong>không tự kiểm tra bằng các chỉ tiêu kinh tế – kỹ thuật</strong> trước khi xuất bản.</p>

<h2>1. Bảng chỉ tiêu tự kiểm khối lượng cầu đường (Rule-of-Thumb)</h2>
<table class="dt-table">
  <thead>
    <tr><th>Cấu kiện cầu đường</th><th>Hàm lượng thép (kg/m³ BT)</th><th>Tỷ lệ ván khuôn (m²/m³ BT)</th><th>Điểm dễ sai khi bóc tách</th></tr>
  </thead>
  <tbody>
    <tr><td>Cọc khoan nhồi D1000–D1500</td><td>90 – 130 kg/m³</td><td>Không dùng (ống vách)</td><td>Quên tính hệ số giãn nở bê tông hoặc mũi cọc khoan vào đá</td></tr>
    <tr><td>Bệ mố, bệ trụ cầu</td><td>85 – 120 kg/m³</td><td>1,2 – 2,0 m²/m³</td><td>Chưa trừ thể tích đầu cọc ngàm vào bệ (nếu yêu cầu)</td></tr>
    <tr><td>Thân trụ &amp; Xà mũ cầu</td><td>130 – 180 kg/m³</td><td>2,8 – 4,5 m²/m³</td><td>Đếm trùng nút giao thân trụ – xà mũ hoặc quên ván khuôn đáy xà mũ</td></tr>
    <tr><td>Dầm Super-T / Dầm I DƯL</td><td>160 – 220 kg/m³ (+ cáp DƯL)</td><td>4,5 – 6,5 m²/m³</td><td>Nhầm số lượng dầm ngang, cáp dự ứng lực và neo</td></tr>
    <tr><td>Cống hộp BTCT</td><td>110 – 150 kg/m³</td><td>4,0 – 5,5 m²/m³</td><td>Quên trừ khẩu độ thông thủy khi tính bê tông tường cánh</td></tr>
  </tbody>
</table>

<h2>2. Nguyên tắc giải trình hồ sơ Excel khi thẩm tra</h2>
<ul>
  <li><strong>100% công thức sống (Live Formulas):</strong> Mọi ô khối lượng trong bảng Tiên lượng đều liên kết trực tiếp tới sheet Diễn giải trắc ngang / Bảng thống kê cấu kiện (không dán số cứng).</li>
  <li><strong>Truy vết nguồn bản vẽ (Source Traceability):</strong> Ghi rõ tên file PDF/CAD, số hiệu bản vẽ, lý trình <code>Km...</code> và công thức tính để tư vấn thẩm tra kiểm tra trong 10 giây.</li>
</ul>
""",
    },
    {
        "slug": "boc-khoi-luong-dao-dap-dat-nen-duong-va-dieu-phoi",
        "category": "thu-vien-tai-lieu",
        "day": "27",
        "month": "Th11",
        "date_iso": "2026-11-27",
        "diagram": "earthwork",
        "badge": "BÓC KHỐI LƯỢNG ĐƯỜNG",
        "title": "Bóc khối lượng đào đắp đất nền đường, hố móng, mái taluy và điều phối vận chuyển",
        "excerpt": "Công thức chuẩn tính thể tích đào đắp giữa hai mặt cắt trắc ngang, quy đổi hệ số đầm nén K95/K98, hệ số tơi đất và lập bảng điều phối đất dọc tuyến không sai số.",
        "read_time": "9 phút đọc",
        "content_html": """
<p class="lead">Khối lượng đào đắp nền đường và điều phối đất thường chiếm tỷ trọng lớn nhất trong phần đường. Sai sót chỉ 1 cọc lý trình hoặc nhầm hệ số đầm nén có thể làm lệch hàng nghìn mét khối.</p>

<h2>1. Công thức tính thể tích giữa hai mặt cắt liên tiếp</h2>
<div class="dt-formula">V = ((S<sub>1</sub> + S<sub>2</sub>) / 2) × L &nbsp;&nbsp;(với L = |Km<sub>2</sub> − Km<sub>1</sub>|)</div>
<p>Trong đó <code>S<sub>1</sub>, S<sub>2</sub></code> là diện tích đào/đắp trên hai mặt cắt ngang liên tiếp (m²), <code>L</code> là khoảng cách lẻ giữa hai cọc (m). Tại các đoạn chuyển tiếp từ đào sang đắp (mặt cắt không), phải nội suy điểm 0 hoặc tách đúng chiều dài từng phần.</p>

<h2>2. Hệ số quy đổi đất đào tự nhiên sang đất đắp đầm chặt</h2>
<table class="dt-table">
  <thead>
    <tr><th>Độ chặt yêu cầu (K)</th><th>Hệ số chuyển đổi đào → đắp (K<sub>cđ</sub>)</th><th>Ý nghĩa khi điều phối đất</th></tr>
  </thead>
  <tbody>
    <tr><td>Đắp đất nền đường <strong>K95</strong></td><td><code>1,13 – 1,16</code></td><td>Cần 1,13–1,16 m³ đất đào nguyên thổ để đắp được 1,00 m³ đất đầm chặt K95</td></tr>
    <tr><td>Đắp đất nền đường <strong>K98</strong></td><td><code>1,16 – 1,22</code></td><td>Cần 1,16–1,22 m³ đất đào nguyên thổ để đắp được 1,00 m³ đất đầm chặt K98</td></tr>
  </tbody>
</table>
""",
    },
    {
        "slug": "boc-khoi-luong-be-tong-quy-tac-khong-dem-trung",
        "category": "thu-vien-tai-lieu",
        "day": "01",
        "month": "Th12",
        "date_iso": "2026-12-01",
        "diagram": "concrete",
        "badge": "BÓC KHỐI LƯỢNG BÊ TÔNG",
        "title": "Bóc khối lượng bê tông cầu đường: thứ tự cấu kiện và quy tắc không đếm trùng ở nút giao",
        "excerpt": "Quy tắc đo bóc khối lượng bê tông theo chuẩn Bộ Xây dựng: thứ tự ưu tiên bệ – thân trụ – xà mũ – dầm – bản mặt cầu, các phần không phải trừ (cốt thép, lỗ rỗng < 0,1m³).",
        "read_time": "8 phút đọc",
        "content_html": """
<p class="lead">Theo nguyên tắc đo bóc khối lượng xây dựng ban hành kèm Thông tư 36/2026/TT-BXD, khối lượng bê tông được đo bóc theo thể tích hình học thực tế (m³) của từng loại mác bê tông và phân biệt rõ chiều cao thi công, phương pháp đổ (bơm hay thủ công).</p>

<h2>Quy tắc vàng tránh đếm trùng tại nút giao cấu kiện</h2>
<ul>
  <li><strong>Thứ tự ưu tiên từ dưới lên:</strong> Bệ móng/bệ trụ tính trọn khối hình học; thân trụ tính từ mặt trên bệ đến đáy xà mũ; xà mũ tính phần vươn và khối trên đỉnh thân trụ (không cộng chồng vùng giao).</li>
  <li><strong>Các phần KHÔNG trừ khi đo bóc bê tông:</strong> Không trừ thể tích cốt thép, cáp dự ứng lực, bu lông neo, bản mã thép chôn sẵn và các lỗ rỗng, khe hở có thể tích <strong>nhỏ hơn 0,1 m³</strong>.</li>
  <li><strong>Phân tách rõ mác bê tông &amp; phụ gia:</strong> Bê tông bịt đáy dưới nước (đổ bằng ống vữa dâng), bê tông cọc khoan nhồi, bê tông thân trụ và bê tông dầm DƯL phải tách thành các dòng mã định mức riêng biệt.</li>
</ul>
""",
    },
    {
        "slug": "boc-khoi-luong-van-khuon-va-cot-thep-cau-duong",
        "category": "thu-vien-tai-lieu",
        "day": "08",
        "month": "Th12",
        "date_iso": "2026-12-08",
        "diagram": "formwork",
        "badge": "VÁN KHUÔN & CỐT THÉP",
        "title": "Bóc khối lượng ván khuôn & cốt thép: mặt tiếp xúc, chỗ trừ, chỗ không trừ và chỉ tiêu tự kiểm",
        "excerpt": "Nguyên tắc đo bóc diện tích ván khuôn theo bề mặt tiếp xúc trực tiếp với bê tông, phân loại đường kính cốt thép (≤10mm, ≤18mm, >18mm) và quy đổi trọng lượng thép hình.",
        "read_time": "8 phút đọc",
        "content_html": """
<p class="lead">Khối lượng ván khuôn được đo bằng đơn vị <code>100m²</code> theo đúng <strong>diện tích bề mặt ván khuôn tiếp xúc trực tiếp với bê tông</strong>; khối lượng cốt thép được đo bằng đơn vị <code>tấn</code> tách theo 3 nhóm đường kính chuẩn định mức.</p>

<h2>1. Quy tắc đo bóc ván khuôn</h2>
<ul>
  <li><strong>Mặt tiếp xúc:</strong> Chỉ tính các mặt đứng, mặt nghiêng, mặt đáy cấu kiện có chống đỡ ván khuôn. Không tính mặt trên hở (trừ bản nghiêng dốc lớn cần ván khuôn mặt trên).</li>
  <li><strong>Chỗ trừ &amp; chỗ không trừ:</strong> Trừ diện tích lỗ mở lớn hơn <code>1,0 m²</code> và diện tích giao cắt với cấu kiện khác; không trừ các lỗ nhỏ dưới 1,0 m² và không cộng thêm phần ván khuôn vươn ra ngoài để ghép nối.</li>
</ul>

<h2>2. Phân nhóm cốt thép theo Thông tư 38/2026/TT-BXD</h2>
<ul>
  <li><strong>Nhóm 1:</strong> Cốt thép đường kính <code>D ≤ 10mm</code> (thép đai, thép cấu tạo).</li>
  <li><strong>Nhóm 2:</strong> Cốt thép đường kính <code>10mm &lt; D ≤ 18mm</code> (thép chịu lực vừa, bản mặt cầu, tường cánh).</li>
  <li><strong>Nhóm 3:</strong> Cốt thép đường kính <code>D &gt; 18mm</code> (thép chủ cọc khoan nhồi, thân trụ, xà mũ, dầm cầu).</li>
</ul>
""",
    },
    {
        "slug": "huong-dan-noi-suy-bang-33-tach-nha-tam-tt36-2026",
        "category": "thu-vien-tai-lieu",
        "day": "12",
        "month": "Th12",
        "date_iso": "2026-12-12",
        "diagram": "table",
        "badge": "BẢNG 3.3 · 3.6 · 3.7 · 3.8",
        "title": "Hướng dẫn nội suy Chi phí chung (Bảng 3.3), tách Nhà tạm LT (Bảng 3.7) chuẩn Thông tư 36/2026/TT-BXD",
        "excerpt": "Bảng tra đầy đủ tỷ lệ Chi phí chung 8 mốc (≤40 đến >1.000 tỷ), công thức nội suy tuyến tính, hệ số vùng núi 1,1 và ví dụ tính mẫu chuẩn Bảng 3.8 TT 36/2026.",
        "read_time": "10 phút đọc",
        "content_html": """
<p class="lead">Nội suy tuyến tính Chi phí chung (Bảng 3.3) và Chi phí nhà tạm (Bảng 3.7) là bước bắt buộc trong mọi hồ sơ dự toán từ 01/07/2026. Dưới đây là công thức nội suy chuẩn và bảng tỷ lệ chính thức cho công trình Giao thông &amp; Dân dụng.</p>

<h2>1. Công thức nội suy tuyến tính chuẩn</h2>
<div class="dt-formula">N<sub>t</sub> = N<sub>b</sub> − [(N<sub>b</sub> − N<sub>a</sub>) / (G<sub>a</sub> − G<sub>b</sub>)] × (G<sub>t</sub> − G<sub>b</sub>)</div>
<p>Trong đó <code>G<sub>t</sub></code> là Chi phí trực tiếp T (tỷ đồng) cần nội suy; <code>G<sub>b</sub>, G<sub>a</sub></code> là hai mốc cận dưới và cận trên trong Bảng 3.3; <code>N<sub>b</sub>, N<sub>a</sub></code> là tỷ lệ % tương ứng. Với công trình ở vùng núi, biên giới, hải đảo (Mục 3.1.4 TT 36/2026), nhân tỷ lệ nội suy với <strong>hệ số 1,1</strong>.</p>

<h2>2. Tỷ lệ Chi phí chung Bảng 3.3 (Trích 2 nhóm phổ biến)</h2>
<table class="dt-table">
  <thead>
    <tr><th>Loại công trình</th><th>≤40 tỷ</th><th>≤60 tỷ</th><th>≤100 tỷ</th><th>≤300 tỷ</th><th>≤500 tỷ</th><th>≤750 tỷ</th><th>≤1000 tỷ</th><th>&gt;1000 tỷ</th></tr>
  </thead>
  <tbody>
    <tr><td><strong>Công trình Giao thông</strong></td><td>6,2%</td><td>6,0%</td><td>5,6%</td><td>5,3%</td><td>5,1%</td><td>5,0%</td><td>4,9%</td><td>4,6%</td></tr>
    <tr><td><strong>Công trình Dân dụng</strong></td><td>7,3%</td><td>7,1%</td><td>6,7%</td><td>6,5%</td><td>6,2%</td><td>6,1%</td><td>6,0%</td><td>5,8%</td></tr>
  </tbody>
</table>
<p>Dùng ngay <a href="/tra-dinh-muc#tab-calc"><strong>Máy tính Tổng hợp Dự toán Bảng 3.8 TT 36/2026 online</strong></a> để phần mềm tự động nội suy chính xác tới 4 chữ số thập phân!</p>
""",
    },
    {
        "slug": "boc-khoi-luong-ao-duong-mem-va-thoat-nuoc",
        "category": "thu-vien-tai-lieu",
        "day": "10",
        "month": "Th12",
        "date_iso": "2026-12-10",
        "diagram": "road",
        "badge": "ÁO ĐƯỜNG & THOÁT NƯỚC",
        "title": "Bóc khối lượng kết cấu áo đường mềm & thoát nước dọc/ngang: CPĐD, BTN, cống hộp, hố ga",
        "excerpt": "Hướng dẫn phân tách lớp cấp phối đá dăm loại 1 & loại 2, lớp tưới nhựa thấm bám/dính bám (kg/m²), bê tông nhựa nóng C12.5/C19 và cống thoát nước ngang đường.",
        "read_time": "8 phút đọc",
        "content_html": """
<p class="lead">Trong kết cấu mặt đường mềm, các lớp vật liệu có bề rộng mở rộng dần theo mái dốc lề đường (taluy kết cấu áo đường 1:1 hoặc 1:1,5). Nếu lấy cùng một bề rộng mặt đường cho tất cả các lớp sẽ gây thiếu hụt khối lượng cấp phối đá dăm rất lớn.</p>

<h2>Điểm kiểm tra bắt buộc khi bóc kết cấu áo đường</h2>
<ul>
  <li><strong>Mở rộng bề rộng từng lớp kết cấu:</strong> Tính bề rộng trung bình từng lớp BTN C12.5, BTN C19, CPĐD loại 1, CPĐD loại 2 theo đúng cao độ đáy từng lớp trên trắc ngang điển hình.</li>
  <li><strong>Tưới nhựa thấm bám &amp; dính bám:</strong> Tách rõ tiêu chuẩn nhựa thấm bám trên lớp CPĐD (thường 1,0 kg/m²) và nhựa dính bám giữa hai lớp BTN (thường 0,5 kg/m²).</li>
  <li><strong>Trừ phần giao cắt cống / hố ga:</strong> Kiểm tra chiều dài cống ngang theo góc xiên thực tế (<code>L = B / sin(α)</code>) và tách riêng tường đầu, tường cánh, sân cống, đệm cát/đá dăm.</li>
</ul>
""",
    },

    # =========================================================================
    # 5. PHẦN MỀM DỰ TOÁN (3 bài)
    # =========================================================================
    {
        "slug": "lap-du-toan-tu-dong-34-tinh-tren-qs-bridge-road",
        "category": "phan-mem-du-toan",
        "day": "20",
        "month": "Th12",
        "date_iso": "2026-12-20",
        "diagram": "software",
        "badge": "QS BRIDGE & ROAD AUTOMATION",
        "title": "Lập dự toán cầu đường tự động 34 Tỉnh/Thành trên QS Bridge & Road Automation",
        "excerpt": "Kết nối trực tiếp khối lượng bóc tách từ trắc ngang PDF, bản vẽ CAD và mô hình BIM 3D sang Tiên lượng, Chiết tính đơn giá và Tổng hợp kinh phí chuẩn TT 36/37/38/2026.",
        "read_time": "7 phút đọc",
        "content_html": """
<p class="lead">Module <strong>Dự toán xây dựng (TT 36/37/38/2026/TT-BXD)</strong> tích hợp sẵn trong <strong>QS BRIDGE &amp; ROAD AUTOMATION</strong> giúp kỹ sư bỏ qua hoàn toàn bước nhập tay khối lượng vào phần mềm dự toán rời rạc.</p>

<h2>6 ưu thế vượt trội của Module Dự toán tích hợp</h2>
<ol>
  <li><strong>CSDL 34 Tỉnh/Thành mới sau sáp nhập (NQ 202/2025):</strong> Tự động ánh xạ địa bàn cũ, chọn vùng lương theo Phường/Xã và áp khung NĐ 293/2025 (2026) hoặc NĐ 399/2026 (2027).</li>
  <li><strong>Liên kết sống với Bóc tách khối lượng:</strong> Thay đổi 1 mặt cắt trắc ngang PDF hay kích thước trụ cầu BIM 3D, toàn bộ bảng Tiên lượng và Tổng dự toán tự động tính lại tức thì.</li>
  <li><strong>Tự động nội suy Bảng 3.3 &amp; Bảng 3.7:</strong> Tính đúng 100% Bảng 3.8 TT 36/2026 (tách Nhà tạm LT, tự chọn VAT 8%/10% theo ngày lập dự toán).</li>
  <li><strong>Tự động tính 766 giá ca máy &amp; cước vận chuyển Chương AM:</strong> Cập nhật theo giá xăng dầu vùng 1/vùng 2.</li>
  <li><strong>Cô lập dữ liệu theo Project ID:</strong> Nhiều dự án chạy song song không bao giờ lẫn giá vật tư hay đơn giá của nhau.</li>
  <li><strong>Xuất trọn bộ hồ sơ Excel nhiều sheet dùng công thức sống:</strong> Sẵn sàng trình Chủ đầu tư và Tư vấn thẩm tra kiểm tra ngay lập tức.</li>
</ol>
<p><a class="btn btn-primary btn-sm" href="/download">Tải phần mềm QS Bridge &amp; Road Automation →</a></p>
""",
    },
    {
        "slug": "so-sanh-quy-trinh-du-toan-truyen-thong-va-tich-hop-2026",
        "category": "phan-mem-du-toan",
        "day": "11",
        "month": "Th12",
        "date_iso": "2026-12-11",
        "diagram": "compare",
        "badge": "SO SÁNH HIỆU SUẤT",
        "title": "So sánh quy trình lập dự toán truyền thống và quy trình tích hợp Bóc tách – Định mức – Dự toán 2026",
        "excerpt": "Phân tích thời gian, rủi ro sai số và khả năng đáp ứng yêu cầu BIM bắt buộc từ 01/7/2026 giữa cách làm thủ công nhiều phần mềm rời rạc với nền tảng thống nhất.",
        "read_time": "6 phút đọc",
        "content_html": """
<p class="lead">Với cách làm truyền thống, kỹ sư QS phải bóc khối lượng ra một file Excel riêng, sau đó copy-paste sang phần mềm dự toán. Mỗi khi thiết kế thay đổi, việc dò tìm và cập nhật lại hàng trăm dòng tiên lượng tốn rất nhiều thời gian và dễ gây lệch số giữa BOQ và Dự toán.</p>
<p>Khi sử dụng nền tảng tích hợp <strong>QS BRIDGE &amp; ROAD AUTOMATION</strong>, dữ liệu khối lượng — định mức — đơn giá nằm trong cùng một cơ sở dữ liệu dự án, có đầy đủ dấu vết kiểm toán (Audit Trail) giúp rút ngắn <strong>60–75% thời gian lập và bảo vệ dự toán</strong>.</p>
""",
    },
    {
        "slug": "xuat-ho-so-du-toan-excel-cong-thuc-song-chuan-tham-tra",
        "category": "phan-mem-du-toan",
        "day": "04",
        "month": "Th12",
        "date_iso": "2026-12-04",
        "diagram": "excel",
        "badge": "XUẤT EXCEL CÔNG THỨC SỐNG",
        "title": "Hướng dẫn xuất trọn bộ hồ sơ Dự toán Excel nhiều sheet (Tiên lượng, Chiết tính, THKP, Chênh lệch) chuẩn thẩm tra",
        "excerpt": "Cấu trúc 7 sheet chuẩn trong file Excel xuất từ QS Bridge & Road Automation: Bìa hồ sơ, Tổng hợp kinh phí Bảng 3.8, Dự toán hạng mục, Chiết tính đơn giá, Tổng hợp vật tư & Chênh lệch, Giá ca máy và Diễn giải khối lượng.",
        "read_time": "6 phút đọc",
        "content_html": """
<p class="lead">Mọi file Excel dự toán xuất từ <strong>QS BRIDGE &amp; ROAD AUTOMATION</strong> đều giữ nguyên <strong>100% công thức Excel sống</strong> (<code>SUM</code>, <code>ROUND</code>, liên kết chéo giữa các sheet) để bất kỳ chuyên viên thẩm tra nào mở lên cũng có thể kiểm tra tức thì.</p>
<ul>
  <li><strong>Sheet 1 — Tổng hợp kinh phí (Bảng 3.8 TT 36/2026):</strong> Tự động đọc tổng VL/NC/M từ sheet Dự toán hạng mục, tính C, TT, TL, VAT, tách riêng Nhà tạm LT và đọc tổng dự toán bằng chữ tiếng Việt.</li>
  <li><strong>Sheet 2 — Dự toán hạng mục (Tiên lượng):</strong> Chia rõ nhóm Phần đường, Phần cầu, Thoát nước &amp; đất yếu, An toàn giao thông.</li>
  <li><strong>Sheet 3 — Chiết tính đơn giá chi tiết:</strong> Phân tích rõ từng hao phí VL, NC, Máy nhân đơn giá áp dụng.</li>
  <li><strong>Sheet 4 — Tổng hợp vật tư &amp; Chênh lệch:</strong> Bảng tổng hợp toàn bộ vật tư và chênh lệch giá thông báo so với giá gốc địa phương.</li>
  <li><strong>Sheet 5 — Bảng tính Giá nhân công &amp; Ca máy (TT 37/2026):</strong> Minh bạch nguyên giá, khấu hao, sửa chữa, nhiên liệu và lương thợ điều khiển.</li>
</ul>
""",
    },

    # =========================================================================
    # 6. PHẦN MỀM & CÔNG CỤ DỰ TOÁN MIỄN PHÍ (3 bài)
    # =========================================================================
    {
        "slug": "cong-cu-noi-suy-bang-33-va-tong-hop-du-toan-tt36",
        "category": "cong-cu-mien-phi",
        "day": "22",
        "month": "Th12",
        "date_iso": "2026-12-22",
        "diagram": "calc",
        "badge": "CÔNG CỤ MIỄN PHÍ",
        "title": "Công cụ Nội suy Chi phí chung (Bảng 3.3) & Tính Tổng hợp Dự toán (Bảng 3.8 TT 36/2026/TT-BXD) online",
        "excerpt": "Nhập Chi phí trực tiếp (T), chọn Loại công trình, vùng núi và ngày lập dự toán — hệ thống tự động nội suy Chi phí chung, tách Nhà tạm LT và tính Tổng dự toán chuẩn Bảng 3.8 ngay trên trình duyệt.",
        "read_time": "Dùng trực tiếp",
        "tool_anchor": "/tra-dinh-muc#tab-calc",
        "content_html": """
<p class="lead">Thay vì mở bảng Excel tra từng mốc rồi bấm máy tính nội suy thủ công, anh có thể dùng ngay <strong>Công cụ tính nhanh Tổng hợp Dự toán chuẩn Bảng 3.8 Thông tư 36/2026/TT-BXD</strong> hoàn toàn miễn phí ngay trên website.</p>
<ul>
  <li>Hỗ trợ đầy đủ <strong>9 loại công trình</strong> (Giao thông, Hầm giao thông, Dân dụng, Công nghiệp, Hạ tầng kỹ thuật, NN&amp;PTNT, Tu bổ di tích...).</li>
  <li>Tự động nội suy tuyến tính <strong>8 mốc Bảng 3.3</strong> (≤40 tỷ đến &gt;1.000 tỷ) và tùy chọn nhân <strong>hệ số 1,1 vùng núi/hải đảo</strong>.</li>
  <li>Tách riêng <strong>Chi phí nhà tạm (LT)</strong> theo Bảng 3.7 (theo tuyến / còn lại) và tự động tính VAT 8% (2026) hoặc 10% (2027).</li>
</ul>
<p><a class="btn btn-primary" href="/tra-dinh-muc#tab-calc">Mở Máy tính Tổng hợp Dự toán Bảng 3.8 ngay →</a></p>
""",
    },
    {
        "slug": "cong-cu-tra-cuu-nhan-cong-11-nhom-34-tinh-thanh",
        "category": "cong-cu-mien-phi",
        "day": "19",
        "month": "Th12",
        "date_iso": "2026-12-19",
        "diagram": "wage",
        "badge": "CÔNG CỤ MIỄN PHÍ",
        "title": "Công cụ Tra cứu Đơn giá Nhân công 11 nhóm & Lương tối thiểu vùng 2026/2027 cho 34 Tỉnh/Thành",
        "excerpt": "Tra cứu nhanh địa bàn sáp nhập 34 Tỉnh/Thành mới, phân vùng lương tối thiểu theo NĐ 293/2025 (2026) & NĐ 399/2026 (2027) và bảng quy đổi đơn giá ngày công 11 nhóm bậc 3/7–7/7.",
        "read_time": "Dùng trực tiếp",
        "tool_anchor": "/tra-dinh-muc#tab-provinces",
        "content_html": """
<p class="lead">Công cụ miễn phí giúp kỹ sư dự toán tra nhanh mã tỉnh mới trong danh mục <strong>34 Tỉnh/Thành (NQ 202/2025/QH15)</strong>, kiểm tra tỉnh cũ đã sáp nhập về đâu và xem ngay đơn giá ngày công theo 11 nhóm nhân công Phụ lục III Thông tư 37/2026/TT-BXD.</p>
<p><a class="btn btn-primary" href="/tra-dinh-muc#tab-provinces">Mở Công cụ Tra cứu 34 Tỉnh &amp; Nhân công 11 nhóm →</a></p>
""",
    },
    {
        "slug": "cong-cu-tinh-cuoc-van-chuyen-chuong-am-tt38",
        "category": "cong-cu-mien-phi",
        "day": "17",
        "month": "Th12",
        "date_iso": "2026-12-17",
        "diagram": "truck",
        "badge": "CÔNG CỤ MIỄN PHÍ",
        "title": "Công cụ Tính Cước vận chuyển ô tô (Chương AM — TT 38/2026/TT-BXD) theo cự ly & 5 loại đường",
        "excerpt": "Tự động phân đoạn cự ly 1km đầu, km 2–10 và trên 10km, áp hệ số loại đường 1–5 và tải trọng xe tự đổ để ước tính nhanh chi phí vận chuyển vật liệu/đất đá đến chân công trình.",
        "read_time": "Dùng trực tiếp",
        "tool_anchor": "/tra-dinh-muc#tab-transport",
        "content_html": """
<p class="lead">Nhập cự ly vận chuyển (km), chọn loại đường (Loại 1 → Loại 5) và tải trọng xe tự đổ (7 tấn, 10 tấn, 12+ tấn) để nhận ngay đơn giá cước vận chuyển VNĐ/tấn và công thức diễn giải chuẩn Chương AM Thông tư 38/2026/TT-BXD.</p>
<p><a class="btn btn-primary" href="/tra-dinh-muc#tab-transport">Mở Công cụ Tính Cước vận chuyển Chương AM →</a></p>
""",
    },
]

ARTICLE_BY_SLUG: Dict[str, Dict[str, Any]] = {a["slug"]: a for a in ARTICLES}


def get_categories_with_counts() -> List[Dict[str, Any]]:
    counts: Dict[str, int] = {}
    for a in ARTICLES:
        counts[a["category"]] = counts.get(a["category"], 0) + 1
    out: List[Dict[str, Any]] = []
    for c in CATEGORIES:
        item = dict(c)
        item["count"] = counts.get(c["slug"], 0)
        out.append(item)
    return out


def get_articles(category_slug: Optional[str] = None, query: str = "") -> List[Dict[str, Any]]:
    q = (query or "").strip().lower()
    res: List[Dict[str, Any]] = []
    for a in ARTICLES:
        if category_slug and a["category"] != category_slug:
            continue
        if q:
            hay = f"{a['title']} {a['excerpt']} {a['badge']}".lower()
            if q not in hay:
                continue
        cat = CATEGORY_BY_SLUG.get(a["category"], {})
        item = dict(a)
        item["category_name"] = cat.get("name", "")
        item["category_accent"] = cat.get("accent", "#2868B2")
        res.append(item)
    return res


def get_recent_articles(limit: int = 7) -> List[Dict[str, Any]]:
    sorted_a = sorted(ARTICLES, key=lambda x: x["date_iso"], reverse=True)
    return [dict(a, category_name=CATEGORY_BY_SLUG.get(a["category"], {}).get("name", "")) for a in sorted_a[:limit]]
