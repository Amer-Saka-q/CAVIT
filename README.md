# CAVT × School 42 Hackathon — Amro's Part

**OCR + chunking + vector-ready data for a bilingual Arabic/English RAG chatbot.**

This folder contains the data-preparation side of the project: it turns PDF documents — including scanned Arabic pages — into clean, searchable chunks with metadata that the backend/RAG team can embed into a vector database.

---

## 1. What this project does

The chatbot needs more than raw PDF files. It needs small pieces of text that can be searched, filtered by permissions, and cited back to the original document.

This project does that:

```text
PDF files + manifest.csv
        ↓
read_ocr_pdf.py     ← extracts text layer or runs OCR
        ↓
ingest.py           ← cleans + chunks text, attaches metadata
        ↓
chunks.jsonl        ← one JSON object per chunk, ready for embeddings
        ↓
build_index.py      ← optional FAISS vector index
        ↓
search_index.py     ← optional local search test
```

### Main goals

- Read both **selectable-text PDFs** and **scanned/image-only PDFs**.
- Support **Arabic and English** OCR.
- Return extracted text as **structured data**, not just printed output.
- Split pages into **chunks** with overlap for embedding.
- Keep metadata for:
  - citations: `doc_id`, `page`, `source`, `title`
  - access control: `access_role`
  - trust/state: `status`
  - OCR transparency: `method`, `error`
- Handle OCR limitations honestly by keeping `method` and `error` fields.

---

## 2. Current data included

| Item | Description |
|---|---|
| `dataset/` | 105 synthetic sample PDFs |
| `dataset_manifest.csv` | Metadata for all 105 PDFs |
| `chunks.jsonl` | 120 chunks generated from the dataset |
| `sample_data/` | Smaller example PDFs for quick tests |
| `assets/NotoNaskhArabic-Regular.ttf` | Local Arabic font used to generate sample PDFs |

Current `chunks.jsonl` summary:

```text
docs=105  chunks=120
methods={'text-layer': 89, 'ocr': 31}
languages={'en': 62, 'ar': 58}
roles={'staff': 101, 'hr_manager': 19}
statuses={'approved': 37, 'draft': 29, 'superseded': 25, 'pending_followup': 29}
```

---

## 3. Files in this folder

| File | Purpose |
|---|---|
| `read_ocr_pdf.py` | Main PDF reader. Extracts text layer, falls back to OCR, supports page limiting. |
| `ingest.py` | Reads manifest CSV, calls `read_pdf()`, cleans/chunks text, writes `chunks.jsonl`. |
| `chunks.jsonl` | Vector-ready output. One JSON chunk per line. |
| `dataset_manifest.csv` | Metadata source for the 105-PDF sample dataset. |
| `test_pipeline.py` | Quick validation script. |
| `test_chunks.py` | Detailed validation of `chunks.jsonl` metadata and chunk records. |
| `build_index.py` | Optional FAISS + multilingual embedding index builder. |
| `search_index.py` | Optional local semantic-search test over the built index. |
| `make_dataset.py` | Regenerates the 100-document synthetic dataset + manifest. |
| `make_long_docs.py` | Adds 5 long multi-page PDFs to demonstrate chunking. |
| `make_samples.py` | Early sample generator. |
| `README_AMRO_OCR_CHUNKING.md` | Shorter working notes for OCR/chunking. |
| `read_ocr_pdf_system.py`, `read_ocr_pdf_venv.py` | Earlier experimental copies. Use `read_ocr_pdf.py` as the main script. |

---

## 4. Requirements overview

### Required for the normal workflow

| Component | Needed? | Installed how | Notes |
|---|---|---:|---|
| Python 3.9+ | Yes | OS package / python.org | Python 3.10+ recommended |
| PyMuPDF (`fitz`) | Yes | `pip install pymupdf` or apt | Reads/renders PDFs |
| Tesseract OCR + Arabic/English data | Yes for OCR | System package | Used by `tesseract` and `ocrmypdf` engines |

### Optional engines

| Engine | Needed? | Installed how | Notes |
|---|---:|---|---|
| `ocrmypdf` | Optional, recommended | System package | Tesseract-based PDF OCR wrapper |
| EasyOCR | Optional | venv + CPU-only PyTorch | Better Arabic in many cases, heavier |
| PaddleOCR | Optional | venv | Another deep-learning OCR option |

### Optional vector-index step

| Component | Needed? | Installed how | Notes |
|---|---:|---|---|
| `sentence-transformers` | Only for `build_index.py` | venv | Downloads an embedding model on first run |
| `faiss-cpu` | Only for `build_index.py` | venv | Local vector index |
| `numpy` | Only for vector scripts | venv | Usually installed with the above |

> **Important:** External CLI tools (`tesseract`, `ocrmypdf`) should be installed system-wide. Python packages should be installed in a virtual environment if your OS blocks system `pip`.

### Current status on this machine

The `.venv` in this folder already has:

```text
Python 3.12.3
PyMuPDF
torch 2.16.0+cpu
easyocr
faiss-cpu
sentence-transformers
numpy
```

So `build_index.py` and `search_index.py` are ready to run with `.venv/bin/python`.

---

## 5. Install on WSL / Ubuntu / Debian

Recommended setup:

```bash
sudo apt update
sudo apt install -y python3 python3-pip python3-venv \
    tesseract-ocr tesseract-ocr-ara tesseract-ocr-eng \
    ocrmypdf
```

Create a virtual environment:

```bash
cd /mnt/d/unscan/CAVIT
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install pymupdf
```

Verify:

```bash
python --version
python -c "import fitz; print('PyMuPDF OK')"
tesseract --version
tesseract --list-langs | grep -E 'ara|eng'
ocrmypdf --version
```

If `grep` shows `ara` and `eng`, Arabic/English OCR data is installed.

### Alternative: use system Python only

If your system Python already has `fitz`, you can run the scripts with:

```bash
python3 read_ocr_pdf.py sample_data/diwan_001_procurement_procedure_en.pdf
```

If you get `ModuleNotFoundError: No module named 'fitz'`, either activate the venv above or install:

```bash
sudo apt install -y python3-fitz
```

If that package is unavailable on your distro, use the venv + `pip install pymupdf` route.

---

## 6. Install on macOS

```bash
brew install python tesseract tesseract-lang ocrmypdf
```

Create a virtual environment:

```bash
cd /path/to/CAVIT
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install pymupdf
```

Verify:

```bash
python --version
python -c "import fitz; print('PyMuPDF OK')"
tesseract --list-langs
ocrmypdf --version
```

Check that `ara` and `eng` appear in `tesseract --list-langs`.

---

## 7. Install on Windows

### Recommended: use WSL

Native OCRmyPDF support on Windows is limited. The easiest path is WSL:

```powershell
wsl --install -d Ubuntu
```

Then follow the WSL/Ubuntu instructions above.

### Native Windows alternative

1. Install Python 3.10+ from <https://www.python.org/downloads/>.
   - Check **Add Python to PATH** during installation.
2. Install Tesseract OCR, for example the UB Mannheim build:
   - <https://github.com/UB-Mannheim/tesseract/wiki>
   - Install Arabic and English language data.
   - Add the Tesseract install folder to `PATH`.
   - If needed, set `TESSDATA_PREFIX` to the `tessdata` folder.
3. Create a venv in PowerShell:

```powershell
cd C:\path\to\CAVIT
py -3 -m venv .venv
.\.venv\Scripts\activate
python -m pip install --upgrade pip
python -m pip install pymupdf
```

4. Verify:

```powershell
python --version
python -c "import fitz; print('PyMuPDF OK')"
tesseract --version
tesseract --list-langs
ocrmypdf --version
```

For `ocrmypdf` on Windows, use WSL.

---

## 8. Optional: install EasyOCR

EasyOCR can improve Arabic results, but it is much heavier than Tesseract/OCRmyPDF.

### WSL / Linux / macOS

```bash
source .venv/bin/activate
python -m pip install torch --index-url https://download.pytorch.org/whl/cpu
python -m pip install easyocr
```

### Windows PowerShell

```powershell
.\.venv\Scripts\activate
python -m pip install torch --index-url https://download.pytorch.org/whl/cpu
python -m pip install easyocr
```

> Use **CPU-only PyTorch**. Do not install CUDA/NVIDIA packages on small WSL setups — they can break or crash WSL.

Then run:

```bash
python read_ocr_pdf.py sample_data/shared_001_training_report_ar_scanned.pdf --ocr-engine easyocr --lang ar
```

or with the venv explicitly:

```bash
.venv/bin/python read_ocr_pdf.py sample_data/shared_001_training_report_ar_scanned.pdf --ocr-engine easyocr --lang ar
```

---

## 9. Optional: install PaddleOCR

```bash
source .venv/bin/activate
python -m pip install paddleocr paddlepaddle
```

Then run:

```bash
python read_ocr_pdf.py sample_data/shared_001_training_report_ar_scanned.pdf --ocr-engine paddleocr --lang ar
```

PaddleOCR is optional and may be slow/heavy on small machines.

---

## 10. Vector index: install, build, and search

`build_index.py` and `search_index.py` use the prepared `chunks.jsonl`. They do **not** read PDFs directly, so they do not need Tesseract/OCRmyPDF.

### Install on another machine

Only needed if the venv does not already have these packages:

```bash
cd /path/to/CAVIT
.venv/bin/python -m pip install sentence-transformers faiss-cpu
```

Windows PowerShell:

```powershell
.\.venv\Scripts\python.exe -m pip install sentence-transformers faiss-cpu
```

Verify:

```bash
.venv/bin/python -c "import faiss, sentence_transformers, numpy; print('index packages OK')"
```

Expected:

```text
index packages OK
```

### Build the vector index

From the project folder:

```bash
.venv/bin/python build_index.py --chunks chunks.jsonl --out-dir index
```

This creates:

```text
index/index.faiss
index/index_meta.jsonl
index/index_info.json
```

Expected console output includes:

```text
Loading model: intfloat/multilingual-e5-small
Indexed 120 chunks -> index/index.faiss
Metadata -> index/index_meta.jsonl
```

### Search locally

English:

```bash
.venv/bin/python search_index.py \
  --index-dir index \
  --q "What was the procurement procedure?" \
  --role staff
```

Arabic:

```bash
.venv/bin/python search_index.py \
  --index-dir index \
  --q "ما إجراءات التدريب؟" \
  --role staff
```

Restricted role:

```bash
.venv/bin/python search_index.py \
  --index-dir index \
  --q "training report" \
  --role hr_manager
```

Expected result format:

```text
[1] score=0.842  doc=D001  page=1  source=DIWAN  status=approved  role=staff  method=text-layer
    title: Approved Procurement Procedure
    citation: Approved Procurement Procedure (D001, p.1)
    text: ...
```

### Notes

- The default embedding model is `intfloat/multilingual-e5-small`.
- The first run downloads the model from Hugging Face, so it needs internet unless already cached.
- `build_index.py` writes the model name into `index/index_info.json`.
- `search_index.py` reads that model name automatically.
- `search_index.py` filters by `--role` before showing results.
- Keep CPU-only PyTorch. Do not install CUDA/NVIDIA packages.

---

## 11. How to use the project

### A. Extract one PDF

```bash
python3 read_ocr_pdf.py sample_data/diwan_001_procurement_procedure_en.pdf --json-out extracted.json
```

`read_pdf()` returns structured data:

```python
{
  "file_path": str,
  "file_name": str,
  "page_count": int,        # pages actually processed
  "total_pages": int,       # real page count of the PDF
  "start_page": int,
  "max_pages": int | None,
  "pages": [
    {
      "page": int,
      "method": "text-layer" | "ocr",
      "text": str,
      "char_count": int,
      "error": str | None
    }
  ]
}
```

Python import usage:

```python
from read_ocr_pdf import read_pdf

result = read_pdf("dataset/L001_diwan_en_long.pdf")
for page in result["pages"]:
    print(page["page"], page["method"], page["char_count"])
```

### B. Choose an OCR engine

Available engines:

```text
auto       tries OCRmyPDF → Tesseract → EasyOCR → PaddleOCR
tesseract  system Tesseract CLI
ocrmypdf   OCRmyPDF CLI, Tesseract-based PDF OCR wrapper
easyocr    deep-learning OCR, CPU-only PyTorch
paddleocr  deep-learning OCR
```

`auto` uses the fast system CLI engines first. It only tries EasyOCR/PaddleOCR if OCRmyPDF and Tesseract are unavailable, fail, or produce no text.

Examples:

```bash
python3 read_ocr_pdf.py sample_data/shared_001_training_report_ar_scanned.pdf --ocr-engine tesseract --lang ar
python3 read_ocr_pdf.py sample_data/shared_001_training_report_ar_scanned.pdf --ocr-engine ocrmypdf --lang ar
python3 read_ocr_pdf.py sample_data/shared_001_training_report_ar_scanned.pdf --ocr-engine easyocr --lang ar
```

Language codes accepted:

```text
ar, ara       → Tesseract ara
en, eng       → Tesseract eng
ara+eng       → both
```

### C. Limit pages on large PDFs

This is important for 500+ page documents.

```bash
python3 read_ocr_pdf.py big_arabic.pdf --max-pages 10 --lang ar
python3 read_ocr_pdf.py big_arabic.pdf --start-page 100 --max-pages 10 --lang ar
```

- `--max-pages N` processes only N pages.
- `--start-page N` chooses the first page to process.
- Both flags are optional.
- In Python: `read_pdf(path, start_page=100, max_pages=10)`.

### D. Rebuild `chunks.jsonl`

```bash
python3 ingest.py --manifest dataset_manifest.csv --out chunks.jsonl
```

With a specific engine:

```bash
python3 ingest.py --manifest dataset_manifest.csv --out chunks.jsonl --ocr-engine ocrmypdf
```

With page limiting per PDF:

```bash
python3 ingest.py --manifest dataset_manifest.csv --out /tmp/chunks_test.jsonl --max-pages 10
```

### E. Test everything

```bash
python3 test_pipeline.py
```

Expected:

```text
All pipeline checks passed.
docs=105 chunks=120
```

For a thorough check of the ingestion metadata/chunks:

```bash
python3 test_chunks.py
```

It checks JSONL validity, required fields, metadata vs manifest, file paths, page ranges, `chunk_id` format, `char_count`, chunk ordering, page coverage, citations, and role filtering.

For a small or page-limited output:

```bash
python3 test_chunks.py --chunks limited.jsonl --manifest limited_manifest.csv \
  --allow-partial --skip-variety
```

---

## 12. Manifest format

`ingest.py` reads a CSV manifest.

Required columns:

```csv
doc_id,source,file_path
```

Recommended full format:

```csv
doc_id,source,file_path,title,doc_type,date,department,status,access_role,language,ocr_note
D001,DIWAN,dataset/D001_diwan_en.pdf,Approved Procurement Procedure,procedure,2026-01-01,Administration,approved,staff,en,text_layer
```

Notes:

- Relative `file_path` values are resolved relative to the manifest file location.
- UTF-8 with BOM is handled automatically.
- Keep `status` and `access_role` accurate — the RAG backend should filter on them before search.

---

## 13. What `chunks.jsonl` is

JSONL means **JSON Lines**: one complete JSON object per line.

It is not one big JSON array. Example:

```json
{"chunk_id": "D001_p1_c0", "doc_id": "D001", "page": 1, "status": "approved", "access_role": "staff", "text": "..."}
{"chunk_id": "D001_p1_c1", "doc_id": "D001", "page": 1, "status": "approved", "access_role": "staff", "text": "..."}
{"chunk_id": "D002_p1_c0", "doc_id": "D002", "page": 1, "status": "draft", "access_role": "staff", "text": "..."}
```

Each line is one **chunk**, not one whole document.

A chunk record contains:

| Field | Meaning |
|---|---|
| `chunk_id` | Unique ID: `docID_pPAGE_cCHUNK`, e.g. `D001_p1_c0` |
| `doc_id` | Original document ID |
| `source` | `DIWAN`, `SHARED_FOLDER`, etc. |
| `file_path` | Original PDF path |
| `title` | Document title |
| `doc_type` | procedure, report, agreement, etc. |
| `date` | Document date |
| `department` | Owning department |
| `status` | `approved`, `draft`, `superseded`, etc. |
| `access_role` | Who may see the document |
| `language` | `ar` or `en` |
| `page` | Page number for citations |
| `method` | `text-layer` or `ocr` |
| `char_count` | Characters in this chunk |
| `error` | OCR/extraction warning, usually `null` |
| `chunk_index` | Document-wide chunk number; starts at 0 and increases across the document |
| `text` | Actual text to embed/search |

### Chunking rules

- Default max chunk size: **900 characters**.
- Default overlap: **150 characters**.
- Chunks are created **per page**.
- Chunker prefers natural boundaries:
  - paragraph
  - newline
  - sentence
  - space
  - Arabic comma/semicolon

Citations can be built as:

```text
title (doc_id, p.page, source)
```

Example:

```text
Approved Procurement Procedure (D001, p.1, DIWAN)
```

---

## 14. Performance notes

For 8GB machines or WSL with 4GB RAM:

- Prefer `--ocr-engine tesseract` or `--ocr-engine ocrmypdf` over EasyOCR/PaddleOCR.
- Use `--max-pages` while testing large PDFs.
- Lower DPI if needed:

```bash
python3 read_ocr_pdf.py big.pdf --ocr-engine tesseract --lang ar --dpi 150 --max-pages 10
```

- Default DPI is `200`.
- EasyOCR is configured with `gpu=False`, `quantize=True`, image downscaling, and no paragraph post-processing.
- Avoid CUDA/NVIDIA installs.

---

## 15. Troubleshooting

### `externally-managed-environment`

Your OS blocks system `pip install`. Use a venv:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install pymupdf
```

or install the system package via `apt`.

### `ModuleNotFoundError: No module named 'fitz'`

PyMuPDF is missing in the active interpreter.

```bash
source .venv/bin/activate
python -m pip install pymupdf
```

or:

```bash
sudo apt install python3-fitz
```

### `No module named 'faiss'` or `No module named 'sentence_transformers'`

These are only needed for `build_index.py` and `search_index.py`. Install them in the venv:

```bash
.venv/bin/python -m pip install sentence-transformers faiss-cpu
```

Then verify:

```bash
.venv/bin/python -c "import faiss, sentence_transformers; print('OK')"
```

### Model download fails or first build is slow

The first `build_index.py` run downloads `intfloat/multilingual-e5-small`. It needs internet access. After the first download, the model is cached and later runs are local.

Check connectivity, then retry:

```bash
.venv/bin/python build_index.py --chunks chunks.jsonl --out-dir index
```

### `tesseract: command not found`

Install the system CLI:

```bash
sudo apt install tesseract-ocr tesseract-ocr-ara tesseract-ocr-eng
```

On Windows, add the Tesseract install directory to `PATH`.

### `Error opening data file .../ara.traineddata`

Arabic language data is missing.

```bash
sudo apt install tesseract-ocr-ara
```

### `ocrmypdf: command not found`

Install it system-wide:

```bash
sudo apt install ocrmypdf
```

On macOS:

```bash
brew install ocrmypdf
```

On Windows, use WSL.

### Arabic looks garbled in the terminal

This is often terminal RTL rendering, not bad OCR. Redirect output to a file:

```bash
python3 read_ocr_pdf.py sample_data/shared_001_training_report_ar_scanned.pdf --ocr-engine ocrmypdf --lang ar > out.txt
```

Then open `out.txt` in a text editor.

### `The fitz API is deprecated ...` warning

This is a harmless PyMuPDF warning. The scripts still work.

### OCR is slow

Use page limiting:

```bash
python3 read_ocr_pdf.py big.pdf --max-pages 10
python3 ingest.py --manifest dataset_manifest.csv --out chunks.jsonl --max-pages 10
```

Also try a lower DPI:

```bash
python3 read_ocr_pdf.py big.pdf --dpi 150 --max-pages 10
```

---

## 16. Quick demo

```bash
cd /mnt/d/unscan/CAVIT

python3 test_pipeline.py

python3 read_ocr_pdf.py sample_data/diwan_001_procurement_procedure_en.pdf --json-out extracted.json

python3 read_ocr_pdf.py sample_data/shared_001_training_report_ar_scanned.pdf \
  --ocr-engine ocrmypdf --lang ar > out.txt

python3 read_ocr_pdf.py dataset/L001_diwan_en_long.pdf --start-page 3 --max-pages 2 \
  --json-out limited.json > limited.txt

python3 ingest.py --manifest dataset_manifest.csv --out chunks.jsonl --ocr-engine ocrmypdf

python3 test_chunks.py

.venv/bin/python build_index.py --chunks chunks.jsonl --out-dir index

.venv/bin/python search_index.py \
  --index-dir index \
  --q "What was the procurement procedure?" \
  --role staff

.venv/bin/python search_index.py \
  --index-dir index \
  --q "ما إجراءات التدريب؟" \
  --role staff
```

That is the whole handoff:

```text
structured extraction → chunks with metadata → vector-ready JSONL → FAISS index → search
```
