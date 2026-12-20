"""
Ingest PDFs for the CAVT AI Documentation Officer (Amro: OCR + chunking).

What it does:
- Reads a manifest CSV (metadata: source, status, access_role, etc.)
- Uses read_ocr_pdf.read_pdf() to RETURN structured extraction:
  - text layer first
  - OCR fallback for scanned/image-only pages
- Cleans and chunks text per page
- Writes JSONL records ready for embedding/indexing (Mo's vector DB step)

Usage:
  python3 ingest.py --manifest manifest.csv --out chunks.jsonl

Output JSONL fields (one per chunk):
  chunk_id, doc_id, source, file_path, title, doc_type, date, department,
  status, access_role, language, page, method, char_count, error,
  chunk_index, text
"""

import argparse
import csv
import json
import re
import sys
from pathlib import Path

from read_ocr_pdf import positive_int, read_pdf


def clean_text(text):
    """Normalize OCR/PDF whitespace while keeping paragraph breaks."""
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def chunk_text(text, max_chars=900, overlap=150):
    """
    Character-based chunker with overlap, designed for mixed Arabic/English.

    - max_chars: maximum characters per chunk
    - overlap: number of repeated characters between consecutive chunks
    - prefers natural boundaries: paragraph, line, sentence, space
    """
    text = clean_text(text)
    if not text:
        return []
    if len(text) <= max_chars:
        return [text]

    chunks = []
    start = 0
    while start < len(text):
        end = min(start + max_chars, len(text))

        if end < len(text):
            window = text[start:end]
            for sep in ["\n\n", "\n", ". ", " ", "، ", "؛ "]:
                pos = window.rfind(sep)
                if pos > max_chars * 0.5:
                    end = start + pos + len(sep)
                    break

        chunk = text[start:end].strip()
        if chunk:
            chunks.append(chunk)

        if end >= len(text):
            break
        start = max(0, end - overlap)

    return chunks


def read_manifest(manifest_path):
    with open(manifest_path, newline="", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)
        rows = list(reader)

    required = {"doc_id", "source", "file_path"}
    if not rows:
        raise SystemExit(f"Manifest is empty: {manifest_path}")
    missing = required - set(rows[0].keys())
    if missing:
        raise SystemExit(f"Manifest missing required columns: {sorted(missing)}")
    return rows


def make_chunk_record(row, pdf_path, page, chunk_index, text):
    return {
        "chunk_id": f"{row.get('doc_id', 'DOC')}_p{page['page']}_c{chunk_index}",
        "doc_id": row.get("doc_id", ""),
        "source": row.get("source", ""),
        "file_path": pdf_path,
        "title": row.get("title", ""),
        "doc_type": row.get("doc_type", ""),
        "date": row.get("date", ""),
        "department": row.get("department", ""),
        "status": row.get("status", ""),
        "access_role": row.get("access_role", ""),
        "language": row.get("language", ""),
        "page": page.get("page"),
        "method": page.get("method"),
        "char_count": len(text),
        "error": page.get("error"),
        "chunk_index": chunk_index,
        "text": text,
    }


def ingest(manifest_path, out_path, lang="ara+eng", dpi=200, max_chars=900, overlap=150,
           ocr_engine="auto", start_page=None, max_pages=None):
    manifest = read_manifest(manifest_path)
    base_dir = Path(manifest_path).resolve().parent
    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)

    total_chunks = 0
    total_pages = 0
    total_docs = 0

    with open(out_path, "w", encoding="utf-8") as out:
        for row in manifest:
            file_path = row["file_path"].strip()
            pdf_path = Path(file_path)
            if not pdf_path.is_absolute():
                pdf_path = (base_dir / pdf_path).resolve()

            if not pdf_path.exists():
                print(f"[WARN] missing file, skipping: {pdf_path}", file=sys.stderr)
                continue

            # Pick OCR language from manifest when possible (better accuracy).
            doc_lang = (row.get("language") or "").strip().lower()
            if doc_lang == "ar":
                ocr_lang = "ara"
            elif doc_lang == "en":
                ocr_lang = "eng"
            else:
                ocr_lang = lang

            try:
                result = read_pdf(
                    pdf_path,
                    lang=ocr_lang,
                    dpi=dpi,
                    ocr_engine=ocr_engine,
                    start_page=start_page,
                    max_pages=max_pages,
                )
            except Exception as e:
                print(f"[WARN] failed to read {pdf_path}: {e}", file=sys.stderr)
                continue

            total_docs += 1
            doc_chunk_index = 0

            for page in result["pages"]:
                total_pages += 1
                text = clean_text(page.get("text", ""))
                page_method = page.get("method")

                if not text:
                    record = make_chunk_record(row, str(pdf_path), page, 0, "")
                    record["note"] = "no_text_detected"
                    out.write(json.dumps(record, ensure_ascii=False) + "\n")
                    total_chunks += 1
                    continue

                chunks = chunk_text(text, max_chars=max_chars, overlap=overlap)
                for chunk in chunks:
                    record = make_chunk_record(row, str(pdf_path), page, doc_chunk_index, chunk)
                    out.write(json.dumps(record, ensure_ascii=False) + "\n")
                    doc_chunk_index += 1
                    total_chunks += 1

            pages_info = f"{result['page_count']} pages"
            if result.get("total_pages") != result["page_count"]:
                pages_info = f"{result['page_count']}/{result['total_pages']} pages"
            print(
                f"[OK] {row.get('doc_id')} ({pdf_path.name}) -> "
                f"{doc_chunk_index} chunks, {pages_info}"
            )

    print(f"\nDone. docs={total_docs} pages={total_pages} chunks={total_chunks}")
    print(f"Output: {out_path}")


def main():
    parser = argparse.ArgumentParser(description="Ingest PDFs into JSONL chunks for RAG indexing.")
    parser.add_argument("--manifest", default="manifest.csv", help="Path to manifest CSV")
    parser.add_argument("--out", default="chunks.jsonl", help="Output JSONL path")
    parser.add_argument("--lang", default="ara+eng", help="Tesseract languages (e.g. ara+eng)")
    parser.add_argument("--dpi", type=int, default=200, help="Render DPI for OCR (lower uses less memory)")
    parser.add_argument("--max-chars", type=int, default=900, help="Max characters per chunk")
    parser.add_argument("--overlap", type=int, default=150, help="Overlap characters between chunks")
    parser.add_argument("--ocr-engine", default="auto", choices=["auto", "tesseract", "ocrmypdf", "easyocr", "paddleocr"],
                        help="OCR engine (auto prefers ocrmypdf/tesseract, then easyocr/paddleocr)")
    parser.add_argument("--start-page", type=positive_int, default=1,
                        help="First page to process in each PDF (1-based, default: 1)")
    parser.add_argument("--max-pages", type=positive_int, default=None,
                        help="Only process this many pages from each PDF (default: all)")
    args = parser.parse_args()

    ingest(
        args.manifest,
        args.out,
        lang=args.lang,
        dpi=args.dpi,
        max_chars=args.max_chars,
        overlap=args.overlap,
        ocr_engine=args.ocr_engine,
        start_page=args.start_page,
        max_pages=args.max_pages,
    )


if __name__ == "__main__":
    main()
