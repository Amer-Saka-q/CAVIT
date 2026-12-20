"""
Add a few long multi-page PDFs so chunking/overlap is observable in chunks.jsonl.

Creates L001-L005 in dataset/ and appends them to dataset_manifest.csv.
"""

import csv
import io
from pathlib import Path

import fitz
from PIL import Image, ImageDraw, ImageFont

FONT_EN = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
FONT_AR = str(Path(__file__).resolve().parent / "assets" / "NotoNaskhArabic-Regular.ttf")
if not Path(FONT_AR).exists():
    FONT_AR = FONT_EN

OUT = Path("dataset")
MANIFEST = Path("dataset_manifest.csv")


def en_page_text(doc_id, page_no, topic):
    return "\n\n".join(
        [
            f"{doc_id} - {topic} (Page {page_no})",
            f"This is page {page_no} of a long synthetic document used to test chunking. The AI agent should be able to retrieve any section and cite the page number.",
            "Section A - Context",
            "CAVT receives many official and operational documents. Staff need reliable answers with evidence. This procedure explains how requests are reviewed, approved, recorded and followed up.",
            "Section B - Steps",
            "1. Submit the request form with all supporting documents. 2. Check the document status. 3. Confirm the responsible department. 4. Record the decision. 5. Archive the final copy.",
            "Section C - Quality notes",
            "The agent must not invent facts. If the evidence is missing, contradictory, unclear or scanned with low quality, the agent must say so. Human approval is required before any simulated filing action.",
            f"End of page {page_no}. Document reference: {doc_id}.",
        ]
    )


def ar_page_text(doc_id, page_no, topic):
    return "\n\n".join(
        [
        f"{doc_id} - {topic} (صفحة {page_no})",
        f"هذه صفحة رقم {page_no} من وثيقة تجريبية طويلة تُستخدم لاختبار التقطيع والاقتباسات. يجب على الوكيل استرجاع أي قسم والاستشهاد برقم الصفحة.",
        "القسم أ - السياق",
        "يتلقى مركز CAVT عددا كبيرا من الوثائق الرسمية والتشغيلية. يحتاج الموظفون إلى إجابات موثوقة مدعومة بالأدلة. توضح هذه الوثيقة كيفية مراجعة الطلبات واعتمادها وتسجيلها ومتابعتها.",
        "القسم ب - الخطوات",
        "1. إرسال نموذج الطلب مع جميع المستندات الداعمة. 2. التحقق من حالة المستند. 3. تأكيد القسم المسؤول. 4. تسجيل القرار. 5. أرشفة النسخة النهائية.",
        "القسم ج - ملاحظات الجودة",
        "يجب ألا يخترع الوكيل معلومات. إذا كانت الأدلة مفقودة أو متناقضة أو غير واضحة أو كانت مسوحة بدقة منخفضة، يجب أن يذكر ذلك. يتطلب الأمر موافقة بشرية قبل أي إجراء أرشفة محاكى.",
        f"نهاية الصفحة {page_no}. رقم الوثيقة: {doc_id}.",
        ]
    )


def make_long_text_pdf(path, pages_text):
    doc = fitz.open()
    for text in pages_text:
        page = doc.new_page()
        page.insert_textbox(fitz.Rect(45, 45, 550, 790), text, fontsize=9, fontfile=FONT_EN, fontname="helv")
    doc.save(path)
    doc.close()


def make_long_scanned_pdf(path, pages_text, lang, low_quality=False):
    font_path = FONT_AR if lang == "ar" else FONT_EN
    fontsize = 26 if lang == "ar" else 22
    font = ImageFont.truetype(font_path, fontsize)

    doc = fitz.open()
    for text in pages_text:
        img = Image.new("RGB", (1500, 2100), "white")
        draw = ImageDraw.Draw(img)
        draw.multiline_text((50, 50), text, fill="black", font=font, spacing=16)
        if low_quality:
            img = img.resize((900, 1260))
        bio = io.BytesIO()
        img.save(bio, format="PNG")
        page = doc.new_page()
        page.insert_image(page.rect, stream=bio.getvalue())
    doc.save(path)
    doc.close()


def main():
    specs = [
        ("L001", "DIWAN", "en", "Long Procurement Guideline", "procedure", "approved", "Administration", "staff", False),
        ("L002", "SHARED_FOLDER", "ar", "دليل التدريب الطويل", "report", "draft", "وحدة التدريب", "staff", False),
        ("L003", "DIWAN", "en", "Partner Agreement Full Notes", "agreement", "approved", "Institutional Relations", "staff", False),
        ("L004", "SHARED_FOLDER", "ar", "سياسة الأرشفة التفصيلية", "policy", "approved", "الإدارة", "staff", True),
        ("L005", "DIWAN", "en", "Scanned Audit Note Long", "note", "pending_followup", "Finance", "staff", True),
    ]

    new_rows = []

    with open(MANIFEST, newline="", encoding="utf-8-sig") as f:
        rows = list(csv.DictReader(f))
    rows = [r for r in rows if not r.get("doc_id", "").startswith("L00")]

    for doc_id, source, lang, title, doc_type, status, department, access_role, scanned in specs:
        pages = []
        for p in range(1, 5):
            if lang == "en":
                pages.append(en_page_text(doc_id, p, title))
            else:
                pages.append(ar_page_text(doc_id, p, title))

        filename = f"{doc_id}_{source.lower()}_{lang}{'_scanned' if scanned else ''}_long.pdf"
        path = OUT / filename
        if scanned:
            make_long_scanned_pdf(path, pages, lang, low_quality=(doc_id == "L004"))
        else:
            make_long_text_pdf(path, pages)

        new_rows.append(
            {
                "doc_id": doc_id,
                "source": source,
                "file_path": f"dataset/{filename}",
                "title": title,
                "doc_type": doc_type,
                "date": "2026-04-15",
                "department": department,
                "status": status,
                "access_role": access_role,
                "language": lang,
                "ocr_note": "low_quality_scan" if doc_id == "L004" else ("scanned" if scanned else "text_layer"),
            }
        )
        print("created", path)

    fieldnames = [
        "doc_id", "source", "file_path", "title", "doc_type", "date",
        "department", "status", "access_role", "language", "ocr_note",
    ]
    with open(MANIFEST, "w", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows + new_rows)

    print(f"Updated manifest: {MANIFEST}")


if __name__ == "__main__":
    main()
