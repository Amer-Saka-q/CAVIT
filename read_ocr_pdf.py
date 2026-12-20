"""
Extract text from PDFs (text-layer or OCR fallback) and RETURN structured data.

Import usage (use this from other scripts):
  from read_ocr_pdf import read_pdf
  result = read_pdf("file.pdf")
  for page in result["pages"]:
      print(page["page"], page["method"], page["text"])

CLI usage (still prints, and can save JSON):
  python3 read_ocr_pdf.py "file.pdf"
  python3 read_ocr_pdf.py "file.pdf" --json-out extracted.json
  python3 read_ocr_pdf.py "file.pdf" --ocr-engine easyocr --lang ar
  python3 read_ocr_pdf.py "file.pdf" --ocr-engine ocrmypdf --lang ar
  python3 read_ocr_pdf.py "big.pdf" --max-pages 10
  python3 read_ocr_pdf.py "big.pdf" --start-page 100 --max-pages 10

OCR engines (local/free):
  - tesseract  (default fallback; installed system-wide)
  - ocrmypdf   (Tesseract-based PDF OCR wrapper; good for PDF workflow)
  - easyocr    (better for Arabic in many cases; needs: pip install easyocr)
  - paddleocr  (good Arabic support; needs: pip install paddleocr paddlepaddle)

Requirements:
- Python: PyMuPDF (pip pymupdf OR apt python3-fitz)
- OCR: at least one engine installed
  Ubuntu/WSL: sudo apt install tesseract-ocr tesseract-ocr-ara tesseract-ocr-eng
"""

import argparse
import io
import json
import os
import subprocess
import tempfile
from pathlib import Path

import fitz  # PyMuPDF


# Cache heavy OCR readers so we don't reload models per page.
_EASYOCR_READER = None
_PADDLEOCR_READER = None


def _normalize_langs(lang):
    """Return (tesseract_lang, easyocr_langs, paddle_lang) from a simple lang string."""
    raw = (lang or "ara+eng").lower().replace("_", "+")
    parts = [p for p in raw.replace(",", "+").split("+") if p]
    # normalize common names
    norm = []
    for p in parts:
        if p in ("ar", "ara", "arabic"):
            norm.append("ar")
        elif p in ("en", "eng", "english"):
            norm.append("en")
        else:
            norm.append(p)
    if not norm:
        norm = ["ar", "en"]
    # dedupe keep order
    seen = set()
    norm2 = []
    for p in norm:
        if p not in seen:
            norm2.append(p)
            seen.add(p)
    norm = norm2

    tess_map = {"ar": "ara", "en": "eng"}
    tess = "+".join(tess_map.get(p, p) for p in norm)
    easy = [p for p in norm if p in ("ar", "en")] or ["ar", "en"]
    # PaddleOCR uses lang codes like en, ar, arabic etc; 'ar' works in recent versions.
    paddle = "ar" if norm == ["ar"] else ("en" if norm == ["en"] else "en")
    return tess, easy, paddle


def ocr_with_tesseract(img_bytes, lang="ara+eng", dpi=300):
    tess_lang, _, _ = _normalize_langs(lang)
    with tempfile.NamedTemporaryFile(suffix=".png", delete=False) as tmp:
        tmp.write(img_bytes)
        tmp_path = tmp.name
    try:
        # --psm 6 works well for a single block/page of text
        result = subprocess.run(
            ["tesseract", tmp_path, "stdout", "-l", tess_lang, "--psm", "6"],
            capture_output=True,
            text=True,
        )
        if result.returncode != 0:
            result = subprocess.run(
                ["tesseract", tmp_path, "stdout", "-l", tess_lang],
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


def ocr_with_ocrmypdf(img_bytes, lang="ara+eng"):
    """OCR image bytes using the system `ocrmypdf` CLI.

    ocrmypdf works on PDFs, so this creates a temporary one-page image PDF,
    runs ocrmypdf with a text sidecar, then returns the sidecar text.
    """
    tess_lang, _, _ = _normalize_langs(lang)

    with tempfile.TemporaryDirectory() as tmpdir:
        input_pdf = Path(tmpdir) / "page.pdf"
        output_pdf = Path(tmpdir) / "ocred.pdf"
        sidecar = Path(tmpdir) / "text.txt"

        # Create a one-page PDF from the rendered page image
        doc = fitz.open()
        page = doc.new_page()
        page.insert_image(page.rect, stream=img_bytes)
        doc.save(str(input_pdf))
        doc.close()

        cmd = [
            "ocrmypdf",
            "--language", tess_lang,
            "--sidecar", str(sidecar),
            "--output-type", "pdf",
            "--optimize", "0",
            "--force-ocr",
            str(input_pdf),
            str(output_pdf),
        ]
        result = subprocess.run(cmd, capture_output=True, text=True)
        if result.returncode != 0:
            err = (result.stderr or result.stdout).strip()
            raise RuntimeError(err or f"ocrmypdf exited with code {result.returncode}")

        if not sidecar.exists():
            raise RuntimeError("ocrmypdf did not create a sidecar text file")

        text = sidecar.read_text(encoding="utf-8", errors="replace")
        return text.replace("\f", "\n")


def ocr_with_easyocr(img_bytes, lang="ara+eng"):
    global _EASYOCR_READER
    _, easy_langs, _ = _normalize_langs(lang)
    import easyocr  # pip install easyocr
    import numpy as np
    from PIL import Image

    if _EASYOCR_READER is None or set(getattr(_EASYOCR_READER, "lang_list", [])) != set(easy_langs):
        # Low-memory settings for 8GB laptops / small WSL.
        _EASYOCR_READER = easyocr.Reader(easy_langs, gpu=False, verbose=False, quantize=True)

    img = Image.open(io.BytesIO(img_bytes)).convert("RGB")
    # Downscale large pages to reduce memory usage/crashes on small WSL setups.
    max_side = 1600
    w, h = img.size
    scale = min(1.0, max_side / float(max(w, h)))
    if scale < 1.0:
        img = img.resize((max(1, int(w * scale)), max(1, int(h * scale))))

    arr = np.array(img)
    # paragraph=False uses less post-processing; we join lines ourselves.
    results = _EASYOCR_READER.readtext(arr, detail=0, paragraph=False)
    return "\n".join(str(r).strip() for r in results if str(r).strip())


def ocr_with_paddleocr(img_bytes, lang="ara+eng"):
    global _PADDLEOCR_READER
    _, easy_langs, paddle_lang = _normalize_langs(lang)
    from paddleocr import PaddleOCR  # pip install paddleocr paddlepaddle
    import numpy as np
    from PIL import Image

    # For mixed Arabic+English, Arabic model is usually the better choice.
    if "ar" in easy_langs:
        paddle_lang = "ar"
    elif paddle_lang == "en":
        paddle_lang = "en"

    if _PADDLEOCR_READER is None or getattr(_PADDLEOCR_READER, "_cavt_lang", None) != paddle_lang:
        _PADDLEOCR_READER = PaddleOCR(use_angle_cls=True, lang=paddle_lang, show_log=False)
        _PADDLEOCR_READER._cavt_lang = paddle_lang

    img = Image.open(io.BytesIO(img_bytes)).convert("RGB")
    arr = np.array(img)
    result = _PADDLEOCR_READER.ocr(arr, cls=True)
    lines = []
    for page in result or []:
        for item in page or []:
            # item: [box, (text, score)]
            if isinstance(item, (list, tuple)) and len(item) >= 2:
                text = item[1][0] if isinstance(item[1], (list, tuple)) else str(item[1])
                if str(text).strip():
                    lines.append(str(text).strip())
    return "\n".join(lines)


def ocr_page(page, lang="ara+eng", dpi=200, engine="auto"):
    """OCR one PDF page by rendering it to an image."""
    # Lower default DPI to reduce memory usage on 8GB laptops/WSL.
    pix = page.get_pixmap(dpi=dpi)
    img_bytes = pix.tobytes("png")
    return ocr_image_bytes(img_bytes, lang=lang, dpi=dpi, engine=engine)


def ocr_image_bytes(img_bytes, lang="ara+eng", dpi=300, engine="auto"):
    """OCR image bytes using the selected local engine."""
    engine = (engine or "auto").lower().strip()
    errors = []

    def try_engine(name, fn):
        try:
            text = fn()
            return text if isinstance(text, str) else str(text)
        except Exception as e:
            errors.append(f"{name}: {e}")
            return None

    if engine == "tesseract":
        out = try_engine("tesseract", lambda: ocr_with_tesseract(img_bytes, lang=lang, dpi=dpi))
        if out is None:
            raise RuntimeError("; ".join(errors))
        return out

    if engine == "ocrmypdf":
        out = try_engine("ocrmypdf", lambda: ocr_with_ocrmypdf(img_bytes, lang=lang))
        if out is None:
            raise RuntimeError("; ".join(errors))
        return out

    if engine == "easyocr":
        out = try_engine("easyocr", lambda: ocr_with_easyocr(img_bytes, lang=lang))
        if out is None:
            raise RuntimeError("; ".join(errors))
        return out

    if engine == "paddleocr":
        out = try_engine("paddleocr", lambda: ocr_with_paddleocr(img_bytes, lang=lang))
        if out is None:
            raise RuntimeError("; ".join(errors))
        return out

    # auto: prefer the fast system CLI engines first, then heavier Python models.
    # If an engine is not installed, fails, or returns no text, try the next one.
    engines = [
        ("ocrmypdf", lambda: ocr_with_ocrmypdf(img_bytes, lang=lang)),
        ("tesseract", lambda: ocr_with_tesseract(img_bytes, lang=lang, dpi=dpi)),
        ("easyocr", lambda: ocr_with_easyocr(img_bytes, lang=lang)),
        ("paddleocr", lambda: ocr_with_paddleocr(img_bytes, lang=lang)),
    ]
    last_engine = engines[-1][0]
    for name, fn in engines:
        out = try_engine(name, fn)
        if out is not None:
            # Return non-empty text immediately. Only the final engine may stop
            # the chain with an empty result.
            if out.strip() or name == last_engine:
                return out
            continue

    # if every engine failed with errors, raise; otherwise return empty
    if errors:
        # if tesseract also failed, raise full error list
        raise RuntimeError("; ".join(errors))
    return ""


def positive_int(value):
    """argparse helper: accept only positive integers."""
    try:
        n = int(value)
    except (TypeError, ValueError):
        raise argparse.ArgumentTypeError(f"expected a positive integer, got {value!r}")
    if n < 1:
        raise argparse.ArgumentTypeError(f"expected a positive integer, got {value!r}")
    return n


def resolve_page_numbers(total_pages, start_page=None, max_pages=None):
    """Return the 1-based page numbers to process."""
    start = 1 if start_page is None else int(start_page)
    if start < 1:
        raise ValueError("start_page must be >= 1")

    if max_pages is None:
        end = total_pages
    else:
        max_pages = int(max_pages)
        if max_pages < 1:
            raise ValueError("max_pages must be >= 1")
        end = min(total_pages, start + max_pages - 1)

    if start > total_pages:
        return []
    return list(range(start, end + 1))


def is_garbled_text(text):
    """Detect broken PDF text extraction (common with some Arabic-embedded fonts)."""
    if not text:
        return False
    bad = text.count("\ufffd") + text.count("?")
    if bad >= max(5, len(text) * 0.05):
        return True
    letters = sum(ch.isalpha() for ch in text)
    return len(text) > 20 and letters < len(text) * 0.2


def read_pdf(path, lang="ara+eng", dpi=200, ocr_engine="auto",
             start_page=None, max_pages=None):
    """
    Read a PDF and RETURN structured extraction.

    Optional page limiting:
      start_page : first page to process (1-based, default: 1)
      max_pages  : how many pages to process (default: all remaining pages)
    """
    pdf_path = Path(path).resolve()
    doc = fitz.open(pdf_path)
    total_pages = len(doc)
    page_numbers = resolve_page_numbers(total_pages, start_page, max_pages)

    pages = []
    for page_num in page_numbers:
        page = doc[page_num - 1]
        text = ""
        method = "text-layer"
        error = None

        try:
            text = page.get_text("text", sort=True).strip()
        except Exception as e:
            error = f"text extraction error: {e}"
            text = ""

        # Fall back to OCR when there is no text, or when text extraction is garbled.
        if not text or is_garbled_text(text):
            if text and is_garbled_text(text):
                error = "text-layer looked garbled; used OCR fallback"
            method = "ocr"
            try:
                text = ocr_page(page, lang=lang, dpi=dpi, engine=ocr_engine).strip()
            except Exception as e:
                if not text:
                    error = f"ocr error: {e}"
                    text = ""
                else:
                    error = f"ocr fallback failed: {e}"

        pages.append(
            {
                "page": page_num,
                "method": method,
                "text": text,
                "char_count": len(text),
                "error": error,
            }
        )

    doc.close()

    return {
        "file_path": str(pdf_path),
        "file_name": pdf_path.name,
        "page_count": len(pages),
        "total_pages": total_pages,
        "start_page": 1 if start_page is None else int(start_page),
        "max_pages": None if max_pages is None else int(max_pages),
        "pages": pages,
    }


def print_result(result):
    print(f"File: {result['file_name']}")
    start = result.get("start_page") or 1
    max_pages = result.get("max_pages")
    if start > 1 or max_pages is not None:
        limit = "all" if max_pages is None else max_pages
        print(
            f"Pages processed: {result['page_count']} / {result['total_pages']} "
            f"(start_page={start}, max_pages={limit})\n"
        )
    else:
        print(f"Pages: {result['page_count']}\n")
    for p in result["pages"]:
        print(f"=== Page {p['page']} ({p['method']}) ===")
        if p.get("error"):
            print(f"[{p['error']}]")
        print(p["text"] if p["text"] else "[No text detected]")
        print()


def main():
    parser = argparse.ArgumentParser(description="Extract PDF text/OCR and return structured data.")
    parser.add_argument("pdf", help="Path to PDF file")
    parser.add_argument("--lang", default="ara+eng", help="OCR languages (e.g. ara+eng, ar, en)")
    parser.add_argument("--dpi", type=int, default=200, help="DPI for OCR rendering (lower uses less memory)")
    parser.add_argument("--ocr-engine", default="auto", choices=["auto", "tesseract", "ocrmypdf", "easyocr", "paddleocr"],
                        help="OCR engine (auto prefers ocrmypdf/tesseract, then easyocr/paddleocr)")
    parser.add_argument("--start-page", type=positive_int, default=1,
                        help="First page to process (1-based, default: 1)")
    parser.add_argument("--max-pages", type=positive_int, default=None,
                        help="Only process this many pages (default: all)")
    parser.add_argument("--json-out", help="Optional path to save structured extraction JSON")
    args = parser.parse_args()

    result = read_pdf(
        args.pdf,
        lang=args.lang,
        dpi=args.dpi,
        ocr_engine=args.ocr_engine,
        start_page=args.start_page,
        max_pages=args.max_pages,
    )

    if args.json_out:
        out_path = Path(args.json_out)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"Saved structured extraction to {out_path}\n")

    print_result(result)


if __name__ == "__main__":
    main()
