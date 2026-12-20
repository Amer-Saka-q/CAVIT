"""
OCR PDF reader for VENV Python.

Usage:
  source .venv/bin/activate
  python read_ocr_pdf_venv.py "path/to/file.pdf"

What it does:
- Opens a PDF.
- For each page, tries to read built-in text first.
- If no text is found (scanned page), renders the page as an image and runs OCR
  using pytesseract (Python wrapper for Tesseract).

Requirements:
  python3 -m venv .venv
  source .venv/bin/activate
  pip install pymupdf pytesseract pillow

  And install the Tesseract OCR engine (system package):
    sudo apt install tesseract-ocr tesseract-ocr-ara tesseract-ocr-eng
"""

import io
import sys

import fitz  # PyMuPDF (venv package: pymupdf)


def ocr_page(page, lang="ara+eng", dpi=300):
    """OCR a single PDF page by rendering it to an image."""
    try:
        import pytesseract
        from PIL import Image
    except ImportError as e:
        raise SystemExit(
            "Missing OCR Python packages. Activate the venv and install with:\n"
            "  source .venv/bin/activate\n"
            "  pip install pymupdf pytesseract pillow"
        ) from e

    pix = page.get_pixmap(dpi=dpi)
    img = Image.open(io.BytesIO(pix.tobytes("png")))
    return pytesseract.image_to_string(img, lang=lang)


def read_pdf(path, lang="ara+eng", dpi=300):
    doc = fitz.open(path)
    print(f"File: {path}")
    print(f"Pages: {len(doc)}\n")

    for i, page in enumerate(doc, start=1):
        # 1) Try normal text extraction first (works for non-scanned PDFs)
        text = page.get_text().strip()
        method = "text-layer"

        # 2) If no text found, fall back to OCR (scanned/image PDF)
        if not text:
            method = "ocr"
            try:
                text = ocr_page(page, lang=lang, dpi=dpi).strip()
            except Exception as e:
                text = f"[OCR ERROR] {e}"

        print(f"=== Page {i} ({method}) ===")
        print(text if text else "[No text detected]")
        print()


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print('Usage: python read_ocr_pdf_venv.py "path/to/file.pdf"')
        sys.exit(1)

    read_pdf(sys.argv[1])
