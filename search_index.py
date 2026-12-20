"""
Quick local search test over the built index (for Amro/Mo debugging).

Usage:
  source .venv/bin/activate
  python search_index.py --index-dir index --q "What was the procurement procedure?" --role staff

Shows top matches with metadata + citation info. Mo's API should apply the same
role/status filtering before calling the LLM.
"""

import argparse
import json
from pathlib import Path

import faiss
import numpy as np
from sentence_transformers import SentenceTransformer


def load_meta(path):
    rows = []
    with open(path, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                rows.append(json.loads(line))
    return rows


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--index-dir", default="index")
    parser.add_argument("--q", required=True, help="Question (English or Arabic)")
    parser.add_argument("--role", default="staff", help="User role for permission filter demo")
    parser.add_argument("--top-k", type=int, default=5)
    args = parser.parse_args()

    index_dir = Path(args.index_dir)
    info = json.loads((index_dir / "index_info.json").read_text(encoding="utf-8"))
    model = SentenceTransformer(info["model"])
    index = faiss.read_index(str(index_dir / "index.faiss"))
    meta = load_meta(index_dir / "index_meta.jsonl")

    q_emb = model.encode(["query: " + args.q], normalize_embeddings=True)
    q_emb = np.array(q_emb, dtype="float32")
    scores, ids = index.search(q_emb, min(args.top_k * 3, len(meta)))  # overfetch then filter

    print(f"Query: {args.q}")
    print(f"Role filter: {args.role}\n")

    shown = 0
    for score, idx in zip(scores[0], ids[0]):
        if idx < 0:
            continue
        row = meta[int(idx)]

        # IMPORTANT: permission filter (Mo should enforce this server-side)
        allowed_roles = {r.strip() for r in str(row.get("access_role", "")).split(",") if r.strip()}
        if allowed_roles and args.role not in allowed_roles and "public" not in allowed_roles:
            continue

        shown += 1
        print(f"[{shown}] score={float(score):.3f}  doc={row.get('doc_id')}  page={row.get('page')}  source={row.get('source')}  status={row.get('status')}  role={row.get('access_role')}  method={row.get('method')}")
        print(f"    title: {row.get('title')}")
        print(f"    citation: {row.get('title')} ({row.get('doc_id')}, p.{row.get('page')})")
        print(f"    text: {row.get('text')[:260].replace(chr(10),' ')}")
        print()
        if shown >= args.top_k:
            break

    if shown == 0:
        print("No authorized results found.")


if __name__ == "__main__":
    main()
