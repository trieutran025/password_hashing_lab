from __future__ import annotations

import json
import os
import platform
from datetime import datetime
from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd
import psutil
from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.table import WD_CELL_VERTICAL_ALIGNMENT, WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Inches, Pt, RGBColor

BASE_DIR = Path(__file__).resolve().parent
OUTPUT_DIR = BASE_DIR / "outputs"
REPORT_PATH = BASE_DIR / "Bao_cao_san_pham_va_thuc_nghiem_Trieu.docx"
ARCH_PATH = OUTPUT_DIR / "architecture_diagram.png"


def set_cell_shading(cell, fill: str) -> None:
    tc_pr = cell._tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:fill"), fill)
    tc_pr.append(shd)



def set_font(run, name: str = "Times New Roman", size: int = 12, bold: bool = False, italic: bool = False, color=None):
    run.font.name = name
    run._element.rPr.rFonts.set(qn("w:ascii"), name)
    run._element.rPr.rFonts.set(qn("w:hAnsi"), name)
    run._element.rPr.rFonts.set(qn("w:eastAsia"), name)
    run.font.size = Pt(size)
    run.bold = bold
    run.italic = italic
    if color is not None:
        run.font.color.rgb = color



def add_paragraph(doc: Document, text: str, *, style=None, align=WD_ALIGN_PARAGRAPH.JUSTIFY, space_after=6, first_line_indent_cm=0.75):
    p = doc.add_paragraph(style=style)
    p.alignment = align
    p.paragraph_format.space_after = Pt(space_after)
    p.paragraph_format.line_spacing = 1.3
    if first_line_indent_cm:
        p.paragraph_format.first_line_indent = Cm(first_line_indent_cm)
    run = p.add_run(text)
    set_font(run)
    return p



def add_bullet(doc: Document, text: str):
    p = doc.add_paragraph(style="List Bullet")
    p.paragraph_format.space_after = Pt(3)
    run = p.add_run(text)
    set_font(run)
    return p



def add_heading(doc: Document, text: str, level: int = 1):
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(10 if level == 1 else 6)
    p.paragraph_format.space_after = Pt(6)
    p.alignment = WD_ALIGN_PARAGRAPH.LEFT
    run = p.add_run(text)
    if level == 1:
        set_font(run, size=15, bold=True, color=RGBColor(11, 61, 145))
    elif level == 2:
        set_font(run, size=13, bold=True, color=RGBColor(36, 64, 110))
    else:
        set_font(run, size=12, bold=True)
    return p



def add_center_text(doc: Document, text: str, size=12, bold=False, italic=False, color=None, space_after=0):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_after = Pt(space_after)
    run = p.add_run(text)
    set_font(run, size=size, bold=bold, italic=italic, color=color)
    return p



def add_code_block(doc: Document, text: str):
    table = doc.add_table(rows=1, cols=1)
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    table.autofit = False
    table.columns[0].width = Inches(6.1)
    cell = table.cell(0, 0)
    cell.width = Inches(6.1)
    cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
    set_cell_shading(cell, "F7F9FC")
    p = cell.paragraphs[0]
    p.paragraph_format.space_after = Pt(0)
    p.paragraph_format.left_indent = Pt(6)
    p.paragraph_format.right_indent = Pt(6)
    for line in text.splitlines():
        run = p.add_run(line)
        set_font(run, name="Courier New", size=10)
        run.add_break()
    return table



def add_table_from_dataframe(doc: Document, df: pd.DataFrame, column_labels: list[str], widths_cm: list[float]):
    table = doc.add_table(rows=1, cols=len(column_labels))
    table.style = "Table Grid"
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    table.autofit = False
    hdr_cells = table.rows[0].cells
    for idx, label in enumerate(column_labels):
        hdr_cells[idx].text = label
        hdr_cells[idx].vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
        set_cell_shading(hdr_cells[idx], "D9E6F5")
        hdr_cells[idx].width = Cm(widths_cm[idx])
        p = hdr_cells[idx].paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.space_after = Pt(0)
        for run in p.runs:
            set_font(run, size=10, bold=True)
    for _, row in df.iterrows():
        cells = table.add_row().cells
        for idx, value in enumerate(row.tolist()):
            cells[idx].text = str(value)
            cells[idx].width = Cm(widths_cm[idx])
            cells[idx].vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
            p = cells[idx].paragraphs[0]
            p.paragraph_format.space_after = Pt(0)
            p.paragraph_format.line_spacing = 1.15
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER if idx != 1 else WD_ALIGN_PARAGRAPH.LEFT
            for run in p.runs:
                set_font(run, size=10)
    doc.add_paragraph()
    return table



def build_architecture_diagram(path: Path) -> None:
    fig, ax = plt.subplots(figsize=(9, 5.4))
    ax.axis("off")
    boxes = {
        "user": (0.08, 0.72, "Người dùng / Sinh viên\nchạy lệnh CLI"),
        "auth": (0.36, 0.72, "Module xác thực\nregister / login"),
        "alg": (0.66, 0.72, "Module thuật toán\nPBKDF2 / bcrypt / Argon2id"),
        "store": (0.36, 0.36, "Kho dữ liệu JSON\nusers.json"),
        "bench": (0.66, 0.36, "Benchmark Engine\nđo thời gian & bộ nhớ"),
        "report": (0.66, 0.08, "CSV + PNG + HTML dashboard\nđầu vào cho báo cáo"),
    }
    for _, (x, y, text) in boxes.items():
        ax.text(
            x,
            y,
            text,
            ha="center",
            va="center",
            fontsize=11,
            bbox=dict(boxstyle="round,pad=0.55", fc="#EEF3FF", ec="#355C9B", lw=1.5),
            transform=ax.transAxes,
        )
    arrows = [
        ((0.16, 0.72), (0.28, 0.72)),
        ((0.44, 0.72), (0.58, 0.72)),
        ((0.36, 0.64), (0.36, 0.44)),
        ((0.66, 0.64), (0.66, 0.44)),
        ((0.66, 0.28), (0.66, 0.15)),
        ((0.44, 0.72), (0.58, 0.42)),
    ]
    for (x1, y1), (x2, y2) in arrows:
        ax.annotate("", xy=(x2, y2), xytext=(x1, y1), arrowprops=dict(arrowstyle="->", lw=1.4), xycoords=ax.transAxes)
    fig.tight_layout()
    fig.savefig(path, dpi=220, bbox_inches="tight")
    plt.close(fig)



def format_number(value, digits=3):
    if isinstance(value, float):
        return f"{value:.{digits}f}"
    return str(value)



def main() -> None:
    summary_df = pd.read_csv(OUTPUT_DIR / "benchmark_summary.csv")
    tuning_df = pd.read_csv(OUTPUT_DIR / "benchmark_tuning.csv")

    build_architecture_diagram(ARCH_PATH)

    doc = Document()
    section = doc.sections[0]
    section.top_margin = Cm(2.2)
    section.bottom_margin = Cm(2.0)
    section.left_margin = Cm(2.7)
    section.right_margin = Cm(2.2)

    normal_style = doc.styles["Normal"]
    normal_style.font.name = "Times New Roman"
    normal_style._element.rPr.rFonts.set(qn("w:ascii"), "Times New Roman")
    normal_style._element.rPr.rFonts.set(qn("w:hAnsi"), "Times New Roman")
    normal_style.font.size = Pt(12)

    footer = section.footer.paragraphs[0]
    footer.alignment = WD_ALIGN_PARAGRAPH.CENTER
    footer_run = footer.add_run("Trần Lê Quang Triều | Báo cáo sản phẩm và thực nghiệm")
    set_font(footer_run, size=9, italic=True, color=RGBColor(89, 89, 89))

    # Cover page
    add_center_text(doc, "ĐẠI HỌC ĐÀ NẴNG", size=14, bold=True, color=RGBColor(11, 61, 145))
    add_center_text(doc, "TRƯỜNG ĐẠI HỌC SƯ PHẠM", size=13, bold=True, color=RGBColor(11, 61, 145))
    add_center_text(doc, "KHOA TOÁN – TIN", size=12, bold=True, color=RGBColor(11, 61, 145), space_after=30)
    add_center_text(doc, "BÁO CÁO SẢN PHẨM VÀ THỰC NGHIỆM", size=16, bold=True, color=RGBColor(146, 32, 40), space_after=6)
    add_center_text(doc, "ĐÁNH GIÁ VÀ SO SÁNH HIỆU QUẢ CỦA CÁC THUẬT TOÁN LƯU TRỮ MẬT KHẨU NGƯỜI DÙNG", size=15, bold=True, color=RGBColor(146, 32, 40), space_after=22)

    info = doc.add_table(rows=4, cols=2)
    info.alignment = WD_TABLE_ALIGNMENT.CENTER
    info.autofit = False
    info.columns[0].width = Cm(5.5)
    info.columns[1].width = Cm(9.5)
    metadata = [
        ("Sinh viên thực hiện", "Trần Lê Quang Triều"),
        ("Lớp", "22CNTT1"),
        ("Giảng viên hướng dẫn", "TS. Phạm Anh Phương"),
        ("Thời điểm hoàn thiện", "Tháng 3 năm 2026"),
    ]
    for i, (k, v) in enumerate(metadata):
        info.cell(i, 0).text = k
        info.cell(i, 1).text = v
        for j in range(2):
            cell = info.cell(i, j)
            cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
            p = cell.paragraphs[0]
            p.paragraph_format.space_after = Pt(0)
            for run in p.runs:
                set_font(run, size=11, bold=(j == 0))
    doc.add_paragraph()
    add_center_text(doc, "Đà Nẵng, tháng 3 năm 2026", size=12, italic=True)
    doc.add_page_break()

    # Abstract + TOC
    add_heading(doc, "TÓM TẮT", level=1)
    add_paragraph(
        doc,
        "Báo cáo này trình bày sản phẩm mô phỏng và mô-đun thực nghiệm dùng để đánh giá ba kỹ thuật băm mật khẩu phổ biến: PBKDF2-HMAC-SHA256, bcrypt và Argon2id. Sản phẩm cho phép đăng ký người dùng mẫu, lưu hash an toàn, kiểm tra đăng nhập, đồng thời sinh benchmark dưới dạng CSV, biểu đồ PNG và dashboard HTML. Trọng tâm của báo cáo là phân tích thời gian băm, thời gian xác thực và mức tăng bộ nhớ trung bình để từ đó đề xuất thuật toán phù hợp cho từng bối cảnh triển khai.",
    )
    add_paragraph(
        doc,
        "Từ khóa: bảo mật mật khẩu, password hashing, PBKDF2, bcrypt, Argon2id, benchmark, xác thực người dùng.",
        first_line_indent_cm=0.0,
    )
    add_heading(doc, "MỤC LỤC NỘI DUNG", level=1)
    toc_items = [
        "Tóm tắt",
        "Chương 1. Tổng quan bài toán và cơ sở lý thuyết",
        "Chương 2. Thiết kế và cài đặt sản phẩm",
        "Chương 3. Thực nghiệm và kết quả",
        "Chương 4. Đánh giá, kết luận và hướng phát triển",
        "Phụ lục A. Hướng dẫn chạy nhanh",
        "Tài liệu tham khảo",
    ]
    for item in toc_items:
        add_bullet(doc, item)

    # Chapter 1
    add_heading(doc, "CHƯƠNG 1. TỔNG QUAN BÀI TOÁN VÀ CƠ SỞ LÝ THUYẾT", level=1)
    add_heading(doc, "1.1. Bài toán lưu trữ mật khẩu người dùng", level=2)
    add_paragraph(
        doc,
        "Trong hầu hết hệ thống thông tin hiện nay, mật khẩu vẫn là yếu tố xác thực cơ bản nhất. Rủi ro lớn nhất xuất hiện khi máy chủ lưu mật khẩu ở dạng rõ, dùng hàm băm tổng quát quá nhanh, hoặc cấu hình quá yếu khiến kẻ tấn công có thể thực hiện hàng triệu phép thử ngoại tuyến sau khi làm rò rỉ cơ sở dữ liệu. Vì vậy, bài toán không chỉ là băm mật khẩu, mà là băm có muối (salt), có tham số chi phí và đủ chậm để tăng giá thành cho các cuộc tấn công brute-force hoặc dictionary attack.",
    )
    add_paragraph(
        doc,
        "Mục tiêu của đề tài là xây dựng một sản phẩm tối giản nhưng có thể chứng minh ba yêu cầu thực tế: lưu hash đúng cách, xác thực lại khi đăng nhập và benchmark được sự đánh đổi giữa thời gian xử lý với bộ nhớ. Đây là cơ sở để sinh viên rút ra khuyến nghị lựa chọn thuật toán phù hợp cho hệ thống web, dịch vụ nội bộ hoặc môi trường bắt buộc tuân thủ tiêu chuẩn riêng.",
    )
    add_heading(doc, "1.2. Các hình thức tấn công liên quan", level=2)
    add_paragraph(
        doc,
        "Brute-force attack thử toàn bộ không gian ký tự; dictionary attack dùng từ điển mật khẩu phổ biến; rainbow table tận dụng bảng băm dựng sẵn khi hệ thống không có salt; credential stuffing khai thác việc người dùng tái sử dụng mật khẩu giữa nhiều dịch vụ. Do đó một hệ thống lưu trữ mật khẩu tốt phải dùng salt ngẫu nhiên, tham số chi phí đủ lớn và thuật toán có thể nâng cấp dần theo thời gian.",
    )
    add_heading(doc, "1.3. Tiêu chí đánh giá", level=2)
    add_paragraph(
        doc,
        "Trong báo cáo này, ba nhóm tiêu chí được sử dụng gồm: (1) hiệu năng xác thực hợp lệ thông qua thời gian băm và thời gian kiểm tra mật khẩu; (2) chi phí tài nguyên, đặc biệt là mức tăng bộ nhớ trong quá trình xử lý; (3) tính phù hợp triển khai như giới hạn độ dài đầu vào, mức hỗ trợ thư viện, khả năng di trú cấu hình và mức độ thuận tiện khi tích hợp vào ứng dụng Python.",
    )
    add_heading(doc, "1.4. Tóm tắt ba thuật toán nghiên cứu", level=2)
    add_paragraph(
        doc,
        "PBKDF2 là hàm dẫn xuất khóa dựa trên HMAC, cấu hình chi phí thông qua số vòng lặp nên triển khai đơn giản và hỗ trợ rộng. bcrypt có cấu trúc work factor theo lũy thừa, rất quen thuộc trong các hệ thống cũ nhưng có giới hạn 72 byte cho đầu vào. Argon2id là thuật toán memory-hard hiện đại, cho phép đồng thời điều chỉnh thời gian, bộ nhớ và mức song song nên thường được khuyến nghị cho các hệ thống mới.",
    )
    algo_table = pd.DataFrame(
        [
            ["PBKDF2-HMAC-SHA256", "Lặp HMAC nhiều vòng", "Ổn định, tương thích cao, dễ dùng", "Không memory-hard"],
            ["bcrypt", "Work factor log2(rounds)", "Phổ biến, dễ tích hợp", "Giới hạn 72 byte, tốc độ tăng mạnh khi rounds cao"],
            ["Argon2id", "Memory + time + parallelism", "Hiện đại, chống dò tốt nhờ bộ nhớ", "Cần kiểm soát cấu hình RAM khi triển khai"],
        ],
        columns=["Thuật toán", "Cơ chế", "Ưu điểm", "Hạn chế chính"],
    )
    add_table_from_dataframe(doc, algo_table, algo_table.columns.tolist(), [4.0, 4.2, 4.8, 4.2])

    # Chapter 2
    add_heading(doc, "CHƯƠNG 2. THIẾT KẾ VÀ CÀI ĐẶT SẢN PHẨM", level=1)
    add_heading(doc, "2.1. Mục tiêu chức năng", level=2)
    objectives = pd.DataFrame(
        [
            ["Đăng ký người dùng mẫu", "Nhập tên, mật khẩu và chọn thuật toán để sinh hash rồi lưu JSON"],
            ["Đăng nhập và xác thực", "Đọc hash đã lưu, xác minh mật khẩu và báo nhu cầu rehash"],
            ["Benchmark", "Tự động chạy nhiều kịch bản và sinh CSV + PNG + HTML"],
            ["Đầu ra phục vụ báo cáo", "Tạo bảng, biểu đồ và dashboard để chèn vào báo cáo khóa luận"],
        ],
        columns=["Chức năng", "Mô tả"],
    )
    add_table_from_dataframe(doc, objectives, objectives.columns.tolist(), [4.5, 12.7])
    add_heading(doc, "2.2. Kiến trúc tổng thể", level=2)
    add_paragraph(
        doc,
        "Sản phẩm được thiết kế theo hướng mô-đun để dễ giải thích trong báo cáo và dễ mở rộng thành ứng dụng web sau này. Người dùng thao tác qua CLI `main.py`; lớp điều phối gọi module xác thực, module thuật toán và module benchmark. Dữ liệu người dùng được lưu trong file JSON, còn kết quả thực nghiệm được xuất ra thư mục `outputs` dưới dạng CSV, biểu đồ và dashboard HTML.",
    )
    doc.add_picture(str(ARCH_PATH), width=Inches(6.15))
    add_center_text(doc, "Hình 2.1. Kiến trúc logic của sản phẩm", size=10, italic=True, space_after=10)
    add_heading(doc, "2.3. Cấu trúc thư mục và luồng xử lý", level=2)
    add_paragraph(
        doc,
        "Thư mục sản phẩm được tổ chức gọn để bám sát quy trình nghiên cứu. File `main.py` đóng vai trò điểm vào, `algorithms.py` hiện thực ba thuật toán, `user_store.py` chịu trách nhiệm lưu và đọc dữ liệu người dùng, còn `benchmark.py` điều phối phép đo, tổng hợp số liệu và sinh biểu đồ. Cách tổ chức này thuận tiện cho cả việc chạy thử lẫn trình bày trong báo cáo kỹ thuật.",
    )
    add_code_block(doc, "password_hashing_lab/\n├── main.py\n├── password_hashing_lab/\n│   ├── algorithms.py\n│   ├── user_store.py\n│   └── benchmark.py\n├── data/users.json\n└── outputs/*.csv, *.png, dashboard.html")
    add_heading(doc, "2.4. Điểm cài đặt chính", level=2)
    add_paragraph(
        doc,
        "PBKDF2 trong sản phẩm sử dụng `hashlib.pbkdf2_hmac` của Python và mã hóa kết quả theo định dạng có chứa số vòng lặp, salt và digest để thuận tiện xác minh. bcrypt được cài qua thư viện `bcrypt` và có kiểm tra giới hạn 72 byte ngay từ đầu vào nhằm tránh lỗi âm thầm. Argon2id dùng `argon2-cffi` với cấu hình memory-cost 19 MiB, time-cost 2 và parallelism 1 để phù hợp với một benchmark học thuật ở quy mô nhỏ.",
    )
    add_paragraph(
        doc,
        "Một điểm đáng chú ý là module benchmark tách mỗi phép đo vào tiến trình con riêng. Thiết kế này giúp đo mức tăng bộ nhớ tốt hơn và giảm sai lệch do trạng thái bộ nhớ tích lũy giữa các lần thực nghiệm. Sau mỗi vòng, dữ liệu được gom lại thành DataFrame rồi xuất thành các tệp đầu ra sẵn sàng cho việc phân tích.",
    )

    # Chapter 3
    add_heading(doc, "CHƯƠNG 3. THỰC NGHIỆM VÀ KẾT QUẢ", level=1)
    add_heading(doc, "3.1. Môi trường thử nghiệm", level=2)
    env_df = pd.DataFrame(
        [
            ["Hệ điều hành", platform.platform()],
            ["Phiên bản Python", platform.python_version()],
            ["CPU logic", os.cpu_count()],
            ["RAM khả dụng", f"{psutil.virtual_memory().total / 1024**3:.1f} GB"],
            ["Thư viện chính", "bcrypt 5.0.0, argon2-cffi 25.1.0, pandas, matplotlib"],
        ],
        columns=["Thành phần", "Giá trị"],
    )
    add_table_from_dataframe(doc, env_df, env_df.columns.tolist(), [4.5, 12.7])
    add_heading(doc, "3.2. Kịch bản benchmark", level=2)
    add_paragraph(
        doc,
        "Benchmark mặc định dùng năm mẫu mật khẩu ASCII với độ dài tăng dần để tránh sai lệch do riêng một chuỗi đầu vào. Mỗi cấu hình được đo hai lần, sau đó lấy trung bình trên toàn bộ tập mẫu. Chỉ số thu được gồm thời gian băm trung bình, thời gian xác thực trung bình, độ dài chuỗi hash và mức tăng bộ nhớ trung bình trong tiến trình con. Ngoài benchmark mặc định, sản phẩm còn chạy thêm tập tuning để quan sát ảnh hưởng của việc thay đổi tham số chi phí.",
    )
    add_heading(doc, "3.3. Kết quả tổng hợp", level=2)
    summary_table = summary_df.copy()
    summary_table["Cấu hình"] = summary_table["parameters"].apply(lambda x: x.replace('"', ''))
    summary_table = summary_table[["label", "avg_hash_ms", "avg_verify_ms", "avg_peak_rss_mb", "avg_hash_length", "success_rate"]]
    summary_table.columns = [
        "Thuật toán",
        "Băm TB (ms)",
        "Xác thực TB (ms)",
        "Bộ nhớ tăng TB (MB)",
        "Độ dài hash TB",
        "Tỉ lệ đúng (%)",
    ]
    summary_table = summary_table.map(lambda x: format_number(x, 3))
    add_table_from_dataframe(doc, summary_table, summary_table.columns.tolist(), [4.0, 2.4, 2.6, 2.8, 2.3, 2.5])
    add_paragraph(
        doc,
        f"Kết quả cho thấy Argon2id có thời gian băm trung bình khoảng {summary_df.loc[summary_df['algorithm']=='argon2id', 'avg_hash_ms'].iloc[0]:.3f} ms và xác thực khoảng {summary_df.loc[summary_df['algorithm']=='argon2id', 'avg_verify_ms'].iloc[0]:.3f} ms, đồng thời tiêu thụ nhiều bộ nhớ hơn hai thuật toán còn lại. PBKDF2 ở cấu hình 600.000 vòng lặp đạt mức thời gian trung bình {summary_df.loc[summary_df['algorithm']=='pbkdf2', 'avg_hash_ms'].iloc[0]:.3f} ms. bcrypt rounds=12 là cấu hình chậm nhất trong thử nghiệm này với thời gian băm trung bình {summary_df.loc[summary_df['algorithm']=='bcrypt', 'avg_hash_ms'].iloc[0]:.3f} ms.",
    )
    doc.add_picture(str(OUTPUT_DIR / "hash_time.png"), width=Inches(6.0))
    add_center_text(doc, "Hình 3.1. So sánh thời gian băm trung bình", size=10, italic=True, space_after=8)
    doc.add_picture(str(OUTPUT_DIR / "memory_usage.png"), width=Inches(6.0))
    add_center_text(doc, "Hình 3.2. So sánh mức tăng bộ nhớ trung bình", size=10, italic=True, space_after=10)
    add_heading(doc, "3.4. Ảnh hưởng của tham số cấu hình", level=2)
    tuning_subset = tuning_df[["label", "avg_hash_ms", "avg_verify_ms", "avg_peak_rss_mb"]].copy()
    tuning_subset.columns = ["Cấu hình", "Băm TB (ms)", "Xác thực TB (ms)", "Bộ nhớ tăng TB (MB)"]
    tuning_subset = tuning_subset.map(lambda x: format_number(x, 3))
    add_table_from_dataframe(doc, tuning_subset, tuning_subset.columns.tolist(), [5.2, 3.0, 3.0, 3.3])
    add_paragraph(
        doc,
        "Bảng tuning cho thấy chi phí của bcrypt tăng rất nhanh khi tăng rounds từ 10 lên 14, từ khoảng 66 ms lên hơn 1.030 ms. PBKDF2 tăng gần tuyến tính theo số vòng lặp, trong khi Argon2id phản ánh sự đánh đổi trực tiếp giữa bộ nhớ và thời gian. Điều này cho thấy việc chọn tham số không nên theo cảm tính mà cần dựa trên ngưỡng trễ chấp nhận được của hệ thống thực tế.",
    )
    doc.add_picture(str(OUTPUT_DIR / "tuning_hash_time.png"), width=Inches(6.1))
    add_center_text(doc, "Hình 3.3. Ảnh hưởng của tham số cấu hình đến thời gian băm", size=10, italic=True, space_after=10)

    # Chapter 4
    doc.add_page_break()
    add_heading(doc, "CHƯƠNG 4. ĐÁNH GIÁ, KẾT LUẬN VÀ HƯỚNG PHÁT TRIỂN", level=1)
    add_heading(doc, "4.1. So sánh ưu và nhược điểm", level=2)
    add_paragraph(
        doc,
        "Từ cả góc nhìn lý thuyết và thực nghiệm, có thể rút ra ba nhận xét chính. Thứ nhất, Argon2id nổi bật ở khả năng memory-hard nên phù hợp cho hệ thống mới, nhưng cần cân nhắc ngân sách RAM trên máy chủ. Thứ hai, PBKDF2 có ưu thế về tính tương thích và sự đơn giản, phù hợp các môi trường quy định chặt chẽ hoặc cần thư viện chuẩn. Thứ ba, bcrypt vẫn là phương án chấp nhận được ở hệ thống cũ, song hạn chế 72 byte và độ trễ tăng rất mạnh khi nâng rounds khiến nó kém linh hoạt hơn trong giai đoạn mở rộng.",
    )
    recommendation_df = pd.DataFrame(
        [
            ["Hệ thống mới", "Argon2id", "Cân bằng tốt giữa bảo mật hiện đại và khả năng cấu hình"],
            ["Môi trường yêu cầu tương thích rộng / FIPS", "PBKDF2-HMAC-SHA256", "Dễ triển khai, thư viện chuẩn, cấu hình minh bạch"],
            ["Hệ thống cũ đang vận hành", "bcrypt", "Dễ giữ tương thích, nhưng nên có lộ trình chuyển dần sang Argon2id"],
        ],
        columns=["Bối cảnh", "Khuyến nghị", "Lý do"],
    )
    add_table_from_dataframe(doc, recommendation_df, recommendation_df.columns.tolist(), [4.2, 4.2, 8.8])
    add_heading(doc, "4.2. Hạn chế của sản phẩm và thực nghiệm", level=2)
    add_paragraph(
        doc,
        "Sản phẩm hiện tại ưu tiên tính minh họa và khả năng chạy nhanh nên chưa có giao diện web, chưa kết nối cơ sở dữ liệu thật và chưa đo đạc trên nhiều nền tảng phần cứng khác nhau. Bộ mẫu mật khẩu cũng tương đối nhỏ. Vì vậy các con số trong báo cáo cần được hiểu là dữ liệu thực nghiệm đại diện cho một môi trường thử nghiệm có kiểm soát, không phải chuẩn tuyệt đối cho mọi hệ thống triển khai.",
    )
    add_heading(doc, "4.3. Hướng phát triển", level=2)
    add_paragraph(
        doc,
        "Trong giai đoạn tiếp theo, sản phẩm có thể được mở rộng theo ba hướng: xây dựng giao diện web để minh họa quy trình đăng ký/đăng nhập; bổ sung cơ chế rehash tự động khi người dùng đăng nhập thành công; và thực hiện benchmark trên nhiều mức tải đồng thời để đánh giá ảnh hưởng đến độ trễ của toàn hệ thống. Ngoài ra, nhóm chức năng bảo mật có thể được mở rộng sang chính sách mật khẩu, chống credential stuffing và hỗ trợ xác thực đa yếu tố.",
    )
    add_heading(doc, "4.4. Kết luận", level=2)
    add_paragraph(
        doc,
        "Bằng việc hoàn thiện một sản phẩm mô phỏng thực tế và sinh số liệu benchmark tự động, đề tài đã đạt được mục tiêu so sánh ba thuật toán lưu trữ mật khẩu phổ biến trên các khía cạnh có ý nghĩa triển khai. Trong môi trường thử nghiệm này, Argon2id cho kết quả cân bằng tốt nhất giữa tốc độ và mức độ hiện đại, PBKDF2 là lựa chọn vững chắc cho các ràng buộc tương thích, còn bcrypt phù hợp chủ yếu cho các hệ thống kế thừa. Bộ sản phẩm và báo cáo có thể dùng làm nền để tiếp tục hoàn thiện khóa luận cuối kỳ.",
    )

    add_heading(doc, "PHỤ LỤC A. HƯỚNG DẪN CHẠY NHANH", level=1)
    add_paragraph(doc, "Các lệnh dưới đây cho phép giảng viên hoặc người đọc tái hiện nhanh sản phẩm:", first_line_indent_cm=0.0)
    add_code_block(
        doc,
        "pip install -r requirements.txt\npython main.py show-config\npython main.py register alice \"P@ssw0rd2026!\" --algo argon2id\npython main.py login alice \"P@ssw0rd2026!\"\npython main.py benchmark --output outputs --repetitions 2",
    )
    add_paragraph(
        doc,
        "Sau khi chạy xong, người dùng chỉ cần mở `outputs/dashboard.html` để xem bảng tổng hợp và các biểu đồ trực quan, hoặc dùng trực tiếp `benchmark_summary.csv` để chèn vào báo cáo.",
        first_line_indent_cm=0.0,
    )

    add_heading(doc, "TÀI LIỆU THAM KHẢO", level=1)
    refs = [
        "[1] OWASP Foundation, Password Storage Cheat Sheet, truy cập năm 2026.",
        "[2] A. Biryukov, D. Dinu, D. Khovratovich, S. Josefsson, RFC 9106: Argon2 Memory-Hard Function for Password Hashing and Proof-of-Work Applications, 2021.",
        "[3] NIST, SP 800-63B: Digital Identity Guidelines – Authentication and Authenticator Management, Revision 4.",
        "[4] Python Software Foundation, hashlib — Secure hashes and message digests, Python 3.14 documentation.",
        "[5] PyCA, bcrypt 5.0.0 project documentation on PyPI.",
        "[6] Hynek Schlawack et al., argon2-cffi 25.1.0 documentation.",
        "[7] B. Provos, D. Mazières, A Future-Adaptable Password Scheme, USENIX, 1999.",
        "[8] RFC 8018, PKCS #5: Password-Based Cryptography Specification Version 2.1.",
    ]
    for ref in refs:
        add_paragraph(doc, ref, first_line_indent_cm=0.0, space_after=2)

    doc.save(REPORT_PATH)
    print(REPORT_PATH)


if __name__ == "__main__":
    main()
