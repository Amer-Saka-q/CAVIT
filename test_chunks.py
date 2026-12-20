#!/usr/bin/env python3
"""Detailed validation for the ingestion metadata/chunks output.

Checks chunks.jsonl against the manifest and the original PDFs:
- valid JSONL
- required fields present
- correct types and sane values
- char_count matches text length
- chunk_id format matches doc_id/page/chunk_index
- metadata matches the manifest
- PDF paths exist and page numbers are within range
- chunk_index is contiguous per document
- all source pages are covered (unless --allow-partial)
- dataset variety and role filtering still work

Usage:
  python3 test_chunks.py
  python3 test_chunks.py --chunks chunks.jsonl --manifest dataset_manifest.csv
  python3 test_chunks.py --chunks limited.jsonl --manifest limited_manifest.csv --allow-partial --skip-variety
"""

import argparse
import csv
import json
import re
import warnings
from collections import Counter, defaultdict
from pathlib import Path

import fitz

from ingest import chunk_text

warnings.filterwarnings("ignore", message="The fitz API is deprecated")

REQUIRED_FIELDS = {
    "chunk_id", "doc_id", "source", "file_path", "title", "doc_type",
    "date", "department", "status", "access_role", "language", "page",
    "method", "char_count", "error", "chunk_index", "text",
}

MANIFEST_FIELDS = [
    "source", "title", "doc_type", "date", "department",
    "status", "access_role", "language",
]

ALLOWED_METHODS = {"text-layer", "ocr"}
ALLOWED_LANGS = {"ar", "en"}
CHUNK_ID_RE = re.compile(r"^(.+)_p(\d+)_c(\d+)$")


def load_jsonl(path):
    rows = []
    with open(path, encoding="utf-8") as f:
        for line_no, line in enumerate(f, start=1):
            line = line.strip()
            if not line:
                continue
            try:
                rows.append(json.loads(line))
            except json.JSONDecodeError as e:
                raise AssertionError(f"{path}:{line_no}: invalid JSON: {e}")
    if not rows:
        raise AssertionError(f"{path}: no chunks found")
    return rows


def load_manifest(path):
    with open(path, newline="", encoding="utf-8-sig") as f:
        rows = list(csv.DictReader(f))
    if not rows:
        raise AssertionError(f"{path}: manifest is empty")
    required = {"doc_id", "source", "file_path"}
    missing = required - set(rows[0].keys())
    if missing:
        raise AssertionError(f"{path}: missing manifest columns: {sorted(missing)}")

    by_id = {}
    for row in rows:
        doc_id = (row.get("doc_id") or "").strip()
        if not doc_id:
            raise AssertionError(f"{path}: empty doc_id found")
        if doc_id in by_id:
            raise AssertionError(f"{path}: duplicate doc_id in manifest: {doc_id}")
        by_id[doc_id] = row
    return by_id


def resolve_pdf(file_path, base_dir):
    p = Path(file_path)
    return (p if p.is_absolute() else (base_dir / p)).resolve()


def pdf_page_count(path):
    with fitz.open(path) as doc:
        return len(doc)


def split_roles(value):
    return {x.strip() for x in str(value or "").split(",") if x.strip()}


def check_chunking_helper():
    """Check that the chunker itself can split long text with overlap settings."""
    sample = ("Arabic كلمة في الجملة and English sentence. " * 80)
    chunks = chunk_text(sample, max_chars=200, overlap=50)
    assert len(chunks) > 1, "chunk_text() did not split a long sample"
    assert all(0 < len(c) <= 200 for c in chunks), "chunk_text() returned bad chunk sizes"


def main():
    parser = argparse.ArgumentParser(description="Validate chunks.jsonl metadata/chunks.")
    parser.add_argument("--chunks", default="chunks.jsonl")
    parser.add_argument("--manifest", default="dataset_manifest.csv")
    parser.add_argument(
        "--allow-partial",
        action="store_true",
        help="Do not require every source PDF page to appear in the chunks file",
    )
    parser.add_argument(
        "--skip-variety",
        action="store_true",
        help="Skip dataset-variety checks (useful for small test manifests)",
    )
    args = parser.parse_args()

    chunks_path = Path(args.chunks)
    manifest_path = Path(args.manifest)
    assert chunks_path.exists(), f"missing chunks file: {chunks_path}"
    assert manifest_path.exists(), f"missing manifest: {manifest_path}"

    rows = load_jsonl(chunks_path)
    manifest = load_manifest(manifest_path)
    base_dir = manifest_path.resolve().parent

    check_chunking_helper()

    chunk_ids = set()
    page_counts = {}
    seen_pages = defaultdict(set)
    groups_by_doc = defaultdict(list)

    for line_no, row in enumerate(rows, start=1):
        where = f"line {line_no} ({row.get('chunk_id', 'NO_ID')})"

        # 1) Required fields
        missing = REQUIRED_FIELDS - set(row.keys())
        assert not missing, f"{where}: missing fields: {sorted(missing)}"

        # 2) Types and basic values
        for field in ("page", "char_count", "chunk_index"):
            assert isinstance(row[field], int), f"{where}: {field} must be int"
        assert row["page"] >= 1, f"{where}: page must be >= 1"
        assert row["chunk_index"] >= 0, f"{where}: chunk_index must be >= 0"
        assert row["char_count"] == len(row["text"]), (
            f"{where}: char_count={row['char_count']} but len(text)={len(row['text'])}"
        )
        assert row["method"] in ALLOWED_METHODS, f"{where}: bad method={row['method']!r}"
        assert row["language"] in ALLOWED_LANGS, f"{where}: bad language={row['language']!r}"
        assert row["error"] is None or isinstance(row["error"], str), (
            f"{where}: error must be null or string"
        )

        if not row["text"].strip():
            assert row.get("note") == "no_text_detected", (
                f"{where}: empty text without no_text_detected note"
            )

        # 3) chunk_id must encode doc/page/chunk index
        match = CHUNK_ID_RE.match(str(row["chunk_id"]))
        assert match, f"{where}: bad chunk_id format"
        id_doc, id_page, id_chunk = match.groups()
        assert id_doc == row["doc_id"], f"{where}: chunk_id doc mismatch"
        assert int(id_page) == row["page"], f"{where}: chunk_id page mismatch"
        assert int(id_chunk) == row["chunk_index"], f"{where}: chunk_id chunk index mismatch"

        if row["chunk_id"] in chunk_ids:
            raise AssertionError(f"{where}: duplicate chunk_id")
        chunk_ids.add(row["chunk_id"])

        # 4) Metadata must match the manifest
        doc_id = row["doc_id"]
        assert doc_id in manifest, f"{where}: doc_id not found in manifest"
        mrow = manifest[doc_id]
        for field in MANIFEST_FIELDS:
            assert str(row[field]) == str(mrow.get(field, "")), (
                f"{where}: {field}={row[field]!r} != manifest {mrow.get(field, '')!r}"
            )

        expected_pdf = resolve_pdf(mrow["file_path"], base_dir)
        actual_pdf = Path(row["file_path"]).resolve()
        assert actual_pdf == expected_pdf, (
            f"{where}: file_path mismatch: {actual_pdf} != {expected_pdf}"
        )
        assert actual_pdf.exists(), f"{where}: PDF file missing: {actual_pdf}"

        # 5) Page number must be valid for the source PDF
        pdf_key = str(actual_pdf)
        if pdf_key not in page_counts:
            page_counts[pdf_key] = pdf_page_count(actual_pdf)
        total_pages = page_counts[pdf_key]
        assert 1 <= row["page"] <= total_pages, (
            f"{where}: page {row['page']} outside 1..{total_pages}"
        )

        seen_pages[doc_id].add(row["page"])
        page_counts[doc_id] = total_pages
        if row["text"].strip():
            groups_by_doc[doc_id].append(row["chunk_index"])

    # 6) chunk_index must start at 0 and be contiguous for each document
    # Empty-text placeholder rows use chunk_index=0 and are excluded here.
    for doc_id, indexes in groups_by_doc.items():
        expected = list(range(len(indexes)))
        assert sorted(indexes) == expected, (
            f"non-contiguous chunk_index for {doc_id}: {sorted(indexes)} != {expected}"
        )

    # 7) Full page coverage (the main dataset should cover every page)
    if not args.allow_partial:
        for doc_id, pages in seen_pages.items():
            expected_pages = set(range(1, page_counts[doc_id] + 1))
            assert pages == expected_pages, (
                f"page coverage mismatch for {doc_id}: "
                f"got {sorted(pages)} expected {sorted(expected_pages)}"
            )

    # 8) Dataset variety and role-filter simulation
    counters = {field: Counter(r[field] for r in rows) for field in MANIFEST_FIELDS + ["method"]}
    if not args.skip_variety:
        for field, minimum in [
            ("source", 2), ("language", 2), ("status", 2),
            ("access_role", 2), ("method", 2),
        ]:
            assert len(counters[field]) >= minimum, (
                f"not enough variety in {field}: {dict(counters[field])}"
            )

    all_roles = set()
    for row in rows:
        all_roles |= split_roles(row["access_role"])
    for role in all_roles:
        allowed = [
            r for r in rows
            if role in split_roles(r["access_role"]) or "public" in split_roles(r["access_role"])
        ]
        assert allowed, f"role filter returned no chunks for {role!r}"

    # 9) Citation readiness
    for row in rows:
        for field in ("title", "doc_id", "source", "page"):
            assert str(row[field]).strip(), f"citation field empty: {field}"

    print("CHUNKS.JSONL VALIDATION PASSED")
    print(f"file:      {chunks_path}")
    print(f"manifest:  {manifest_path}")
    print(f"chunks:    {len(rows)}")
    print(f"docs:      {len({r['doc_id'] for r in rows})}")
    print(f"pages:     {len({(r['doc_id'], r['page']) for r in rows})}")
    print(f"methods:   {dict(Counter(r['method'] for r in rows))}")
    print(f"languages: {dict(Counter(r['language'] for r in rows))}")
    print(f"roles:     {dict(Counter(r['access_role'] for r in rows))}")
    print(f"statuses:  {dict(Counter(r['status'] for r in rows))}")
    print(f"partial:   {args.allow_partial}")
    print(f"variety:   {not args.skip_variety}")


if __name__ == "__main__":
    main()
