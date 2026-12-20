"""
OCR PDF reader for SYSTEM Python (no venv, no pytesseract package).

Usage:
  python3 read_ocr_pdf_system.py "path/to/file.pdf"

What it does:
- Opens a PDF.
- For each page, tries to read built-in text first.
- If no text is found (scanned page), renders the page as an image and runs OCR
  using the system `tesseract` command.

Requirements (Ubuntu/WSL):
  sudo apt install python3-fitz python3-pil tesseract-ocr tesseract-ocr-ara tesseract-ocr-eng
"""

import os
import subprocess
import sys
import tempfile

import fitz  # PyMuPDF (system package: python3-fitz)


def ocr_page(page, lang="ara+eng", dpi=300):
    """OCR a single PDF page by rendering it to an image and calling tesseract CLI."""
    pix = page.get_pixmap(dpi=dpi)
    with tempfile.NamedTemporaryFile(suffix=".png", delete=False) as tmp:
        tmp.write(pix.tobytes("png"))
        tmp_path = tmp.name
    try:
        result = subprocess.run(
            ["tesseract", tmp_path, "stdout", "-l", lang],
            capture_output=True,
            text=True,
        )
        if result.returncode != 0:
            err = (result.stderr or result.stdout).strip()
            raise RuntimeError(err or f"tesseract exited with code {result.returncode}")
        return result.stdout
    finally:
        try:
            os.remove(tmp_path)
        except OSError:
            pass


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
            except FileNotFoundError:
                text = "[OCR ERROR] tesseract not found. Install: sudo apt install tesseract-ocr tesseract-ocr-ara tesseract-ocr-eng"
            except Exception as e:
                text = f"[OCR ERROR] {e}"

        print(f"=== Page {i} ({method}) ===")
        print(text if text else "[No text detected]")
        print()


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print('Usage: python3 read_ocr_pdf_system.py "path/to/file.pdf"')
        sys.exit(1)

    read_pdf(sys.argv[1])
