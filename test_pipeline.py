"""Quick checks for the OCR -> chunking pipeline."""

import json
from collections import Counter
from pathlib import Path

from read_ocr_pdf import read_pdf


def main():
    required_files = [
        Path("read_ocr_pdf.py"),
        Path("ingest.py"),
        Path("dataset_manifest.csv"),
        Path("chunks.jsonl"),
    ]
    for p in required_files:
        assert p.exists(), f"missing file: {p}"

    # 1) read_pdf must return structured data
    result = read_pdf("sample_data/diwan_001_procurement_procedure_en.pdf")
    assert "file_name" in result and "pages" in result
    assert result["page_count"] == 1
    assert result["pages"][0]["text"].strip()
    assert result["pages"][0]["method"] in {"text-layer", "ocr"}

    # 1b) page limiting must only process the requested pages
    limited = read_pdf("dataset/L001_diwan_en_long.pdf", max_pages=2)
    assert limited["page_count"] == 2
    assert limited["total_pages"] >= 2
    assert [p["page"] for p in limited["pages"]] == [1, 2]
    limited_middle = read_pdf("dataset/L001_diwan_en_long.pdf", start_page=3, max_pages=1)
    assert [p["page"] for p in limited_middle["pages"]] == [3]

    # 2) chunks.jsonl must be readable and rich enough for RAG
    rows = [json.loads(line) for line in Path("chunks.jsonl").read_text(encoding="utf-8").splitlines() if line.strip()]
    assert len(rows) >= 100, f"expected 100+ chunks, got {len(rows)}"
    assert all(r["text"].strip() for r in rows), "found empty chunk"

    fields = {
        "chunk_id", "doc_id", "source", "title", "page", "status",
        "access_role", "language", "method", "chunk_index", "text",
    }
    assert all(fields <= set(r.keys()) for r in rows), "missing metadata fields"

    methods = Counter(r["method"] for r in rows)
    langs = Counter(r["language"] for r in rows)
    roles = Counter(r["access_role"] for r in rows)
    statuses = Counter(r["status"] for r in rows)
    docs = {r["doc_id"] for r in rows}

    assert "ocr" in methods, "no OCR chunks found"
    assert "text-layer" in methods, "no text-layer chunks found"
    assert "ar" in langs and "en" in langs, "dataset is not bilingual"
    assert "staff" in roles and "hr_manager" in roles, "no role variety"
    assert "approved" in statuses and "superseded" in statuses, "no status variety"
    assert len(docs) >= 100, f"expected 100+ docs, got {len(docs)}"

    # 3) long docs should produce multiple page-cited chunks
    long_ids = {r["doc_id"] for r in rows if r["doc_id"].startswith("L00")}
    assert len(long_ids) >= 5, "long multi-page docs missing"

    print("All pipeline checks passed.")
    print(f"docs={len(docs)} chunks={len(rows)}")
    print(f"methods={dict(methods)}")
    print(f"languages={dict(langs)}")
    print(f"roles={dict(roles)}")
    print(f"statuses={dict(statuses)}")


if __name__ == "__main__":
    main()
