"""
Build a simple local vector index from chunks.jsonl (Amro -> handoff to Mo).

This creates:
- index.faiss        (vector index)
- index_meta.jsonl   (chunk metadata/text aligned to vector rows)

Usage:
  python3 -m venv .venv
  source .venv/bin/activate
  pip install sentence-transformers faiss-cpu
  python build_index.py --chunks chunks.jsonl --out-dir index

Notes:
- Uses a multilingual embedding model so English queries can match Arabic text.
- Metadata includes access_role/status/source so Mo's API can filter BEFORE returning results.
"""

import argparse
import json
from pathlib import Path

import faiss
import numpy as np
from sentence_transformers import SentenceTransformer


def load_chunks(path):
    rows = []
    with open(path, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            row = json.loads(line)
            if row.get("text", "").strip():
                rows.append(row)
    return rows


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--chunks", default="chunks.jsonl")
    parser.add_argument("--out-dir", default="index")
    parser.add_argument(
        "--model",
        default="intfloat/multilingual-e5-small",
        help="Multilingual embedding model (good default for EN/AR)",
    )
    args = parser.parse_args()

    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    rows = load_chunks(args.chunks)
    if not rows:
        raise SystemExit("No chunks with text found.")

    print(f"Loading model: {args.model}")
    model = SentenceTransformer(args.model)

    # E5 models expect "passage: " / "query: " prefixes for best quality
    texts = [("passage: " + r["text"]) for r in rows]
    embeddings = model.encode(texts, normalize_embeddings=True, show_progress_bar=True)
    embeddings = np.array(embeddings, dtype="float32")

    dim = embeddings.shape[1]
    index = faiss.IndexFlatIP(dim)  # cosine similarity because vectors are normalized
    index.add(embeddings)

    faiss.write_index(index, str(out_dir / "index.faiss"))
    with open(out_dir / "index_meta.jsonl", "w", encoding="utf-8") as f:
        for i, row in enumerate(rows):
            row = dict(row)
            row["vector_id"] = i
            f.write(json.dumps(row, ensure_ascii=False) + "\n")

    info = {
        "model": args.model,
        "chunks_indexed": len(rows),
        "dimension": dim,
        "index_type": "IndexFlatIP",
        "note": "Use query prefix 'query: ...' when embedding user questions for e5 models.",
    }
    (out_dir / "index_info.json").write_text(json.dumps(info, indent=2), encoding="utf-8")

    print(f"Indexed {len(rows)} chunks -> {out_dir}/index.faiss")
    print(f"Metadata -> {out_dir}/index_meta.jsonl")


if __name__ == "__main__":
    main()
