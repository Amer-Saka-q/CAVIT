"""
Generate sample PDFs (English + Arabic, text-layer and scanned/image-only).

Usage:
  python3 make_samples.py

Creates files under sample_data/ and updates nothing else.
"""
from pathlib import Path
import io
import fitz  # PyMuPDF

FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
FONT_AR = str(Path(__file__).resolve().parent / "assets" / "NotoNaskhArabic-Regular.ttf")
if not Path(FONT_AR).exists():
    FONT_AR = FONT  # fallback, but Arabic OCR will be worse without Noto
OUT = Path("sample_data")
OUT.mkdir(exist_ok=True)


def make_text_pdf(filename, paragraphs, font=FONT, fontsize=11):
    """Create a selectable-text PDF.

    For English, PyMuPDF text layer works well.
    For Arabic with PyMuPDF 1.23, glyph shaping in the text layer can be poor, so
    this writes Arabic as a high-quality image-on-page (OCR-readable) and marks
    it as scanned in the filename/manifest.
    """
    doc = fitz.open()
    page = doc.new_page()
    rect = fitz.Rect(50, 50, 545, 800)
    text = "\n\n".join(paragraphs)

    if font == FONT:
        page.insert_textbox(rect, text, fontsize=fontsize, fontfile=font, fontname="dejavu", align=0)
    else:
        # Arabic: render with a proper Arabic font and place as image (OCR-readable)
        from PIL import Image, ImageDraw, ImageFont
        img = Image.new("RGB", (1400, 2000), "white")
        draw = ImageDraw.Draw(img)
        ar_font = ImageFont.truetype(font, fontsize * 3)
        draw.multiline_text((50, 50), text, fill="black", font=ar_font, spacing=20)
        img_bytes = io.BytesIO()
        img.save(img_bytes, format="PNG")
        page.insert_image(page.rect, stream=img_bytes.getvalue())

    path = OUT / filename
    doc.save(path)
    doc.close()
    print("created", path)
    return path


def make_scanned_pdf(filename, paragraphs, font=FONT, fontsize=11, dpi=220):
    """Create an image-only (scanned) PDF by rendering a text page to an image."""
    # Render text onto a high-res image using the proper font, then embed as image
    from PIL import Image, ImageDraw, ImageFont

    text = "\n\n".join(paragraphs)
    img = Image.new("RGB", (1400, 2000), "white")
    draw = ImageDraw.Draw(img)
    use_font = ImageFont.truetype(font, fontsize * 3)
    draw.multiline_text((50, 50), text, fill="black", font=use_font, spacing=20)
    img_bytes_io = io.BytesIO()
    img.save(img_bytes_io, format="PNG")
    img_bytes = img_bytes_io.getvalue()

    # Then place image into a new PDF (no text layer)
    doc = fitz.open()
    img_page = doc.new_page()
    img_page.insert_image(img_page.rect, stream=img_bytes)
    path = OUT / filename
    doc.save(path)
    doc.close()
    print("created (scanned)", path)
    return path


def main():
    # 1) English text PDF - DIWAN approved procedure
    make_text_pdf(
        "diwan_001_procurement_procedure_en.pdf",
        [
            "CAVT - DIWAN Official Correspondence",
            "Document ID: DIWAN-2026-001",
            "Title: Procurement Procedure",
            "Status: Approved",
            "Version: v2 (latest approved)",
            "Date: 2026-03-01",
            "Department: Administration",
            "1. Purpose\nThis procedure defines the official steps for procurement requests at CAVT.",
            "2. Steps\n- Submit a purchase request form.\n- Obtain department head approval.\n- Obtain two quotations for purchases over 500 JOD.\n- Finance reviews and issues a purchase order.\n- Keep records in DIWAN for audit.",
            "3. Notes\nVersion v1 was superseded on 2026-03-01. This v2 is the latest approved procedure.",
        ],
    )

    # 2) Arabic text PDF - DIWAN partner agreement summary (selectable text layer)
    make_text_pdf(
        "diwan_002_partner_agreement_ar.pdf",
        [
            "مركز CAVT - مراسلات الديوان الرسمية",
            "رقم الوثيقة: DIWAN-2026-002",
            "العنوان: ملخص اتفاقية الشراكة مع الشريك X",
            "الحالة: معتمد",
            "التاريخ: 2026-02-10",
            "القسم: العلاقات المؤسسية",
            "ملخص الاتفاق:\nتم الاتفاق مع الشريك X على تنفيذ برنامج تدريب مشترك خلال عام 2026.",
            "البنود الرئيسية:\n- تقديم 4 ورش تدريبية.\n- مشاركة المواد التدريبية قبل كل ورشة بأسبوع.\n- عقد اجتماع متابعة شهري.\n- إرسال تقرير تقييم نهائي في نهاية البرنامج.",
            "المسؤولية:\nقسم التدريب مسؤول عن التنسيق والمتابعة. قسم المالية مسؤول عن التوثيق المالي.",
        ],
        font=FONT_AR,
    )

    # 3) English text PDF - superseded version
    make_text_pdf(
        "diwan_003_procurement_procedure_v1_en.pdf",
        [
            "CAVT - DIWAN Official Correspondence",
            "Document ID: DIWAN-2025-011",
            "Title: Procurement Procedure",
            "Status: Superseded",
            "Version: v1 (superseded by DIWAN-2026-001 v2)",
            "Date: 2025-01-15",
            "Department: Administration",
            "1. Purpose\nThis procedure defines procurement requests.",
            "2. Steps\n- Submit a purchase request form.\n- Obtain department approval.\n- Finance issues purchase order.",
            "3. Notes\nThis version is superseded. Refer to DIWAN-2026-001 (v2, Approved).",
        ],
    )

    # 4) Arabic scanned PDF (image-only) - training report
    make_scanned_pdf(
        "shared_001_training_report_ar_scanned.pdf",
        [
            "مركز CAVT - مجلد مشترك",
            "رقم الوثيقة: SHARED-2026-007",
            "العنوان: تقرير برنامج التدريب",
            "الحالة: مسودة",
            "التاريخ: 2026-02-20",
            "القسم: وحدة التدريب",
            "محتوى التقرير:\nتم تنفيذ ورشة تدريبية حول إجراءات السلامة بتاريخ 2026-02-18.",
            "التوصيات:\n- تحديث مواد التدريب.\n- أرشفة التقرير في مجلد التدريب/التقارير/2026.\n- تحديد مسؤول المتابعة.",
            "ملاحظة: هذه نسخة مسودة وتحتاج موافقة المسؤول قبل الاعتماد.",
        ],
        font=FONT_AR,
    )

    # 5) English text PDF - shared folder pending follow-up
    make_text_pdf(
        "diwan_004_followup_correspondence_en.pdf",
        [
            "CAVT - DIWAN Official Correspondence",
            "Document ID: DIWAN-2026-010",
            "Title: Follow-up Request - Partner X Training Schedule",
            "Status: Pending Follow-up",
            "Date: 2026-02-25",
            "Department: Institutional Relations",
            "Summary:\nCAVT requested confirmation of the training schedule from Partner X.",
            "Required action:\n- Confirm training dates.\n- Receive signed schedule.\n- Reply to Partner X by 2026-03-05.",
            "Current status:\nNo reply received yet. Follow-up is pending.",
        ],
    )

    # 6) Arabic text PDF - leave policy (approved)
    make_text_pdf(
        "shared_002_leave_policy_ar.pdf",
        [
            "مركز CAVT - مجلد مشترك (سياسات)",
            "رقم الوثيقة: SHARED-2025-003",
            "العنوان: سياسة الإجازات",
            "الحالة: معتمد",
            "التاريخ: 2025-06-01",
            "القسم: الموارد البشرية",
            "1. الهدف\nتنظم هذه السياسة إجراءات طلب الإجازات واعتمادها.",
            "2. الإجراءات\n- تقديم طلب الإجازة قبل 5 أيام عمل.\n- موافقة المدير المباشر.\n- تسجيل الإجازة في نظام الموارد البشرية.",
            "3. ملاحظات\nأي تعديل على السياسة يحتاج موافقة الإدارة.",
        ],
        font=FONT_AR,
    )

    # 7) English scanned PDF (image-only) - low quality simulation note
    make_scanned_pdf(
        "shared_003_scanned_invoice_note_en_scanned.pdf",
        [
            "CAVT - Shared Folder (Finance)",
            "Document ID: SHARED-2026-015",
            "Title: Scanned Invoice Note",
            "Status: Draft",
            "Date: 2026-03-10",
            "Department: Finance",
            "Note:\nThis is a scanned note related to invoice processing.",
            "Action:\nVerify invoice number and vendor name before filing.",
            "Filing suggestion:\nFinance/Invoices/2026 (pending human approval).",
        ],
        dpi=180,
    )

    # 8) Mixed policy English (restricted example)
    make_text_pdf(
        "diwan_005_hr_confidential_en.pdf",
        [
            "CAVT - DIWAN Confidential",
            "Document ID: DIWAN-2026-020",
            "Title: HR Disciplinary Case Summary",
            "Status: Approved",
            "Date: 2026-03-12",
            "Department: HR",
            "CONFIDENTIAL - RESTRICTED",
            "This document contains confidential HR case information.",
            "Access is limited to HR managers only.",
        ],
    )

    print(f"\nDone. Files in: {OUT.resolve()}")


if __name__ == "__main__":
    main()
