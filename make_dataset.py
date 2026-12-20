"""
Generate 100+ synthetic sample PDFs for the CAVT challenge (safe demo data).

Creates:
- dataset/*.pdf
- dataset_manifest.csv

Mix includes:
- DIWAN + shared folder sources
- English + Arabic
- text-layer + scanned/image-only pages
- approved / draft / superseded / pending_followup
- restricted (hr_manager only)
- low-quality scan cases (OCR limitation evidence)

Usage:
  python3 make_dataset.py
"""

import csv
import io
from pathlib import Path

import fitz  # PyMuPDF
from PIL import Image, ImageDraw, ImageFont

FONT_EN = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
FONT_AR = str(Path(__file__).resolve().parent / "assets" / "NotoNaskhArabic-Regular.ttf")
if not Path(FONT_AR).exists():
    FONT_AR = FONT_EN

OUT = Path("dataset")
OUT.mkdir(exist_ok=True)
MANIFEST = Path("dataset_manifest.csv")

DEPARTMENTS = {
    "en": ["Administration", "Finance", "HR", "Training Unit", "Institutional Relations"],
    "ar": ["الإدارة", "المالية", "الموارد البشرية", "وحدة التدريب", "العلاقات المؤسسية"],
}

DOC_TYPES = ["procedure", "agreement", "correspondence", "report", "policy", "note", "hr_case"]

STATUSES = ["approved", "draft", "superseded", "pending_followup"]

EN_TITLES = {
    "procedure": "Approved Procurement Procedure",
    "agreement": "Partner Agreement Summary",
    "correspondence": "Incoming Correspondence Note",
    "report": "Training Program Report",
    "policy": "Internal Policy",
    "note": "Filing Note",
    "hr_case": "Confidential HR Case Summary",
}

AR_TITLES = {
    "procedure": "إجراءات الشراء المعتمدة",
    "agreement": "ملخص اتفاقية شراكة",
    "correspondence": "مذكرة مراسلات واردة",
    "report": "تقرير برنامج تدريبي",
    "policy": "سياسة داخلية",
    "note": "مذكرة أرشفة",
    "hr_case": "ملخص قصة موارد بشرية سرية",
}


def en_content(doc_id, title, doc_type, date, department, status):
    return "\n\n".join(
        [
            "CAVT - Synthetic Sample Record",
            f"Document ID: {doc_id}",
            f"Title: {title}",
            f"Type: {doc_type}",
            f"Status: {status}",
            f"Date: {date}",
            f"Department: {department}",
            "Purpose:\nThis synthetic document is used to test search, citations and document status.",
            "Details:\n- The record contains searchable English text.\n- Metadata is stored in the manifest.\n- The AI agent must cite the document ID and page.",
            "Decision / Action:\nReview the status field before using this record as evidence.",
        ]
    )


def ar_content(doc_id, title, doc_type, date, department, status):
    return "\n\n".join(
        [
            "مركز CAVT - سجل تجريبي اصطناعي",
            f"رقم الوثيقة: {doc_id}",
            f"العنوان: {title}",
            f"النوع: {doc_type}",
            f"الحالة: {status}",
            f"التاريخ: {date}",
            f"القسم: {department}",
            "الهدف:\nتُستخدم هذه الوثيقة التجريبية لاختبار البحث والاقتباسات وحالة المستند.",
            "التفاصيل:\n- تحتوي الوثيقة على نص عربي قابل للقراءة.\n- تُخزن البيانات الوصفية في ملف المانيفست.\n- يجب على الوكيل الاستشهاد برقم الوثيقة ورقم الصفحة.",
            "القرار أو الإجراء:\nيرجى مراجعة حالة المستند قبل استخدامه كدليل.",
        ]
    )


def shape_arabic(text):
    """Best-effort Arabic shaping for image rendering."""
    try:
        import arabic_reshaper
        from bidi.algorithm import get_display
        # reshape line by line to keep layout stable
        lines = []
        for line in text.split("\n"):
            if not line.strip():
                lines.append(line)
                continue
            reshaped = arabic_reshaper.reshape(line)
            lines.append(get_display(reshaped))
        return "\n".join(lines)
    except Exception:
        return text


def make_text_pdf(path, text, lang="en"):
    """Selectable text-layer PDF for English. Arabic is rendered as image for reliable OCR."""
    if lang == "ar":
        # PyMuPDF 1.23 text insertion does not shape Arabic reliably.
        # Render as high-quality image PDF so OCR/text pipeline is usable.
        make_scanned_pdf(path, text, lang="ar", low_quality=False, as_text_pdf=True)
        return

    doc = fitz.open()
    page = doc.new_page()
    rect = fitz.Rect(45, 45, 550, 790)
    page.insert_textbox(rect, text, fontsize=10, fontfile=FONT_EN, fontname="helv", align=0)
    doc.save(path)
    doc.close()


def make_scanned_pdf(path, text, lang, low_quality=False, as_text_pdf=False):
    """Image-only PDF simulating a scan (or Arabic rendered page)."""
    font_path = FONT_AR if lang == "ar" else FONT_EN
    fontsize = 30 if lang == "ar" else 24
    img = Image.new("RGB", (1600, 2200), "white")
    draw = ImageDraw.Draw(img)
    font = ImageFont.truetype(font_path, fontsize)
    render_text = shape_arabic(text) if lang == "ar" else text
    draw.multiline_text((60, 60), render_text, fill="black", font=font, spacing=18, align="right" if lang=="ar" else "left")

    if low_quality:
        # Downscale to simulate a poor scan; OCR will be less reliable.
        img = img.resize((900, 1238))

    bio = io.BytesIO()
    img.save(bio, format="PNG")

    doc = fitz.open()
    page = doc.new_page()
    page.insert_image(page.rect, stream=bio.getvalue())
    doc.save(path)
    doc.close()


def main():
    rows = []

    for i in range(1, 101):
        doc_id = f"D{i:03d}"
        source = "DIWAN" if i % 2 == 1 else "SHARED_FOLDER"
        lang = "en" if i <= 50 else "ar"
        doc_type = DOC_TYPES[(i - 1) % len(DOC_TYPES)]
        status = STATUSES[(i - 1) % len(STATUSES)]
        department = DEPARTMENTS[lang][(i - 1) % len(DEPARTMENTS[lang])]
        title = EN_TITLES[doc_type] if lang == "en" else AR_TITLES[doc_type]
        date = f"2026-{((i - 1) % 12) + 1:02d}-{((i - 1) % 27) + 1:02d}"
        access_role = "hr_manager" if doc_type == "hr_case" or i % 17 == 0 else "staff"

        scanned = (i % 7 == 0) or (lang == "ar" and i % 5 == 0)
        low_quality = (i % 11 == 0)

        filename = f"{doc_id}_{source.lower()}_{lang}{'_scanned' if scanned else ''}.pdf"
        path = OUT / filename

        if lang == "en":
            text = en_content(doc_id, title, doc_type, date, department, status)
        else:
            text = ar_content(doc_id, title, doc_type, date, department, status)

        if scanned:
            make_scanned_pdf(path, text, lang, low_quality=low_quality)
        else:
            make_text_pdf(path, text, lang=lang)

        rows.append(
            {
                "doc_id": doc_id,
                "source": source,
                "file_path": f"dataset/{filename}",
                "title": title,
                "doc_type": doc_type,
                "date": date,
                "department": department,
                "status": status,
                "access_role": access_role,
                "language": lang,
                "ocr_note": "low_quality_scan" if low_quality and scanned else ("scanned" if scanned else "text_layer"),
            }
        )

    with open(MANIFEST, "w", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(
            f,
            fieldnames=[
                "doc_id",
                "source",
                "file_path",
                "title",
                "doc_type",
                "date",
                "department",
                "status",
                "access_role",
                "language",
                "ocr_note",
            ],
        )
        writer.writeheader()
        writer.writerows(rows)

    print(f"Created {len(rows)} PDFs in {OUT.resolve()}")
    print(f"Created manifest: {MANIFEST.resolve()}")


if __name__ == "__main__":
    main()
