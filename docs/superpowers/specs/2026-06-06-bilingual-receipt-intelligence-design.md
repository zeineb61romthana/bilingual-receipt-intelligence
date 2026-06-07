# Bilingual Receipt Intelligence System — Design Spec
**Date:** 2026-06-06
**Status:** Approved

---

## 1. Problem Statement

Accounting teams in North Africa process hundreds of supplier receipts weekly for expense reimbursement. Receipts are photographed on phones and arrive in mixed Arabic/French. Manual data entry is the bottleneck. This system automates structured extraction from receipt images.

This is built as a portfolio piece for a document AI company role. It must demonstrate: production-quality code, a meaningful experiment design, and end-to-end system thinking.

---

## 2. Decisions Log

| Topic | Decision | Rationale |
|---|---|---|
| Environment manager | conda (`environment.yml`) | PaddleOCR CUDA deps are finicky on Windows; conda handles native libs reliably |
| CORU dataset access | `ie` subset downloaded fully; images streamed on demand | Avoids ~15 GB full download; `ie` CSV is small and gives all ground truth labels |
| VLM | Gemini 2.0 Flash via Google AI Studio (free tier, 1500 req/day) | RTX 4060 8GB insufficient for local VLM inference; Gemini handles Arabic+French natively |
| VLM interface | Direct client in `clients/gemini.py`, no abstraction layer | Only one VLM will be used; no abstraction needed |
| FastAPI style | Sync `def` handlers, FastAPI thread pool | PaddleOCR and Gemini SDK are both blocking; async adds complexity with no benefit |
| Streamlit scope | Two tabs: Evaluation results + Live demo | Live demo tab is high signal for a portfolio piece at a document AI company |
| Project layout | Package layout under `src/receipt_intelligence/` | Looks like a real codebase, installable, tests import cleanly |
| Latency targets | None — measure and report | Research/portfolio context; correctness matters more than speed |

---

## 3. Dataset

**CORU** (`abdoelsayed/CORU` on HuggingFace, MIT license)
- 20,000 annotated Arabic-English receipts from real retail settings
- Subsets: `receipt` (images + YOLO/COCO annotations), `ocr` (text line images), `ie` (information extraction CSV), `qa` (QA pairs)

**Usage plan:**
- Download the `ie` subset fully — this is the ground truth for evaluation (structured CSV with extracted fields per receipt)
- Stream `receipt` images on demand during evaluation runs
- Explore structure together in Step 1 before any pipeline code is written

---

## 4. Project Structure

```
bilingual-receipt-intelligence/
├── environment.yml                  # conda environment spec
├── .env                             # GOOGLE_API_KEY (gitignored)
├── .gitignore
├── pyproject.toml                   # package metadata, pip install -e .
│
├── src/
│   └── receipt_intelligence/
│       ├── __init__.py
│       ├── stages/
│       │   ├── __init__.py
│       │   ├── ocr.py               # Stage 1: PaddleOCR wrapper
│       │   ├── extractor.py         # Stage 2: Gemini extraction
│       │   └── validator.py         # Stage 3: arithmetic validation + targeted retry
│       ├── clients/
│       │   ├── __init__.py
│       │   └── gemini.py            # Gemini 2.0 Flash client
│       ├── pipeline.py              # LangGraph graph definition
│       ├── eval/
│       │   ├── __init__.py
│       │   ├── dataset.py           # CORU loader
│       │   ├── metrics.py           # field-level exact match, Arabic normalization
│       │   └── runner.py            # runs 3 conditions, writes results CSV
│       ├── api/
│       │   ├── __init__.py
│       │   └── routes.py            # FastAPI app
│       └── dashboard/
│           └── app.py               # Streamlit app
│
├── tests/
│   ├── test_ocr.py
│   ├── test_extractor.py
│   ├── test_validator.py
│   ├── test_dataset.py
│   └── test_metrics.py
│
├── data/
│   ├── samples/                     # a few receipt images for manual testing
│   └── results/                     # output CSVs from evaluation runner
│
└── docs/
    └── superpowers/
        └── specs/
```

---

## 5. Data Model

All TypedDicts. This is the contract shared across all stages and LangGraph state.

```python
class ReceiptState(TypedDict):
    image_path: str
    ocr_blocks: list[OCRBlock]
    extracted: ExtractedReceipt
    validated: ValidatedReceipt

class OCRBlock(TypedDict):
    text: str
    bbox: list[float]        # [x1, y1, x2, y2], always x1<x2, y1<y2
    language: str            # "ar" | "fr" | "en"
    confidence: float        # 0.0–1.0
    reading_order: int       # assigned after RTL/LTR sorting

class ExtractedReceipt(TypedDict):
    merchant_name: str | None
    date: str | None
    total_ttc: float | None
    total_ht: float | None
    tva_amount: float | None
    line_items: list[LineItem]
    payment_method: str | None
    currency: str
    language_detected: str       # "ar" | "fr" | "mixed"
    extraction_confidence: str   # "high" | "medium" | "low"

class LineItem(TypedDict):
    description: str
    quantity: float
    unit_price: float
    amount: float

class ValidatedReceipt(TypedDict):
    data: ExtractedReceipt
    validation_flags: list[str]  # always a list, empty when clean
    validation_passed: bool
```

---

## 6. Stage-by-Stage Logic

### Stage 1 — OCR (`stages/ocr.py`)

**Input:** `image_path: str`
**Output:** `list[OCRBlock]`

1. Run PaddleOCR with `lang="arabic"` (PP-OCRv5 multilingual — handles Arabic RTL + Latin scripts)
2. For each raw block, detect language using `langdetect` on the text content
3. Sort: Arabic blocks right-to-left (descending x1 within each row), French/English left-to-right (ascending x1). All blocks sorted top-to-bottom by y1 first.
4. Assign `reading_order` index after sorting
5. Normalize bbox to `[x1, y1, x2, y2]` with guaranteed x1<x2, y1<y2

Entry point: `def run_ocr(image_path: str) -> list[OCRBlock]`

### Stage 2 — Extraction (`stages/extractor.py` + `clients/gemini.py`)

**Input:** `image_path: str`, `ocr_blocks: list[OCRBlock]`
**Output:** `ExtractedReceipt`

1. Format OCR blocks as a structured string:
   ```
   [Block 0 | ar | conf=0.94] مرحبا بكم
   [Block 1 | fr | conf=0.98] TOTAL TTC: 120.00
   ```
2. Send to Gemini 2.0 Flash with the original image (as bytes) and the formatted OCR string
3. Prompt enforces: return **only** raw JSON, no markdown, no explanation, missing fields must be `null` not omitted
4. Parse response as JSON
5. On JSON parse failure: retry once with explicit "return only raw JSON, no other text" reinforcement
6. On second failure: return all-null `ExtractedReceipt` with `extraction_confidence: "low"`

Entry point: `def extract(image_path: str, ocr_blocks: list[OCRBlock]) -> ExtractedReceipt`

### Stage 3 — Validation (`stages/validator.py`)

**Input:** `image_path: str`, `extracted: ExtractedReceipt`, `ocr_blocks: list[OCRBlock]`
**Output:** `ValidatedReceipt`

Four checks (each only runs if relevant fields are non-null):
1. `total_ttc ≈ total_ht + tva_amount` (within 5% tolerance)
2. `sum(line_item.amount) ≈ total_ht` (within 5% tolerance)
3. `date` is parseable by `dateutil.parser.parse`
4. `total_ttc > 0`

On failure of checks 1 or 2:
- Locate the bounding box of the relevant total line in `ocr_blocks`
- Crop that image region
- Send a targeted Gemini re-query for that specific field only
- One retry per failed field; if retry also fails, keep the original value and add to `validation_flags`

Entry point: `def validate(image_path: str, extracted: ExtractedReceipt, ocr_blocks: list[OCRBlock]) -> ValidatedReceipt`

---

## 7. LangGraph Pipeline (`pipeline.py`)

```
START → ocr_node → extraction_node → validation_node → END
```

- Each node is a plain function: `(state: ReceiptState) -> dict` returning a partial state update
- Graph compiled once at import time, reused across requests
- **Condition B** (OCR-only regex) bypasses the graph entirely — implemented as a standalone function in `eval/runner.py`

---

## 8. Experiment Design

Three conditions run on the CORU test set:

| Condition | Description |
|---|---|
| A | Gemini 2.0 Flash with image only (no OCR input) |
| B | PaddleOCR text only, parsed with structured regex/rules (no VLM) |
| C | Full pipeline — Gemini 2.0 Flash with image + PaddleOCR structured output |

**Metrics per condition:**
- Field-level exact match: `merchant_name`, `date` (after normalization), `total_ttc` (within 1%), `line_item count`
- Split by language: Arabic-dominant / French-dominant / Mixed (definition of dominance TBD in Step 1 dataset exploration — either from a CORU `ie` label if one exists, or derived from the proportion of Arabic vs Latin OCR blocks per receipt)
- End-to-end accuracy: % of receipts with ALL four fields correct
- Average latency per receipt (seconds)
- Validation catch rate: % of arithmetic errors detected by Stage 3

**Output:** One CSV per condition in `data/results/`. A `compare.py` script produces the final summary table.

---

## 9. Evaluation Metrics (`eval/metrics.py`)

- **Exact match:** direct string equality after normalization
- **Numeric match:** within 1% relative tolerance for `total_ttc`
- **Arabic Unicode normalization:** strip tatweel, normalize hamza variants, remove diacritics before string comparison
- **Date normalization:** parse both predicted and ground truth with `dateutil`, compare as `date` objects
- **`None` vs `null` handling:** treat Python `None` and JSON `null` identically — both count as "field not extracted"

---

## 10. FastAPI (`api/routes.py`)

```
POST /extract    # multipart image upload → ValidatedReceipt JSON
GET  /health     # {"status": "ok"}
```

- Pipeline graph compiled once in FastAPI `lifespan` context manager, stored in `app.state`
- Sync `def` route handlers; FastAPI runs them in its thread pool

---

## 11. Streamlit Dashboard (`dashboard/app.py`)

**Tab 1 — Evaluation Results**
- Reads `data/results/results_condition_*.csv`
- Summary metrics table: conditions A / B / C side by side
- Per-language breakdown
- Per-receipt detail table with receipt image preview on row click

**Tab 2 — Live Demo**
- File uploader (JPEG/PNG)
- On upload: POST to `/extract`, display returned JSON alongside the image
- OCR bounding boxes overlaid on image using `PIL.ImageDraw`
- `validation_flags` displayed with green (passed) / red (flagged) indicator

---

## 12. Tests

### `test_ocr.py`
- Arabic text blocks are ordered RTL correctly
- French text blocks are ordered LTR correctly
- Mixed receipt produces separate Arabic and French blocks
- Blurry/low-quality image returns a result without crashing
- Bbox always `[x1, y1, x2, y2]` with x1<x2, y1<y2

### `test_extractor.py`
- Output is always valid JSON (never raw text, never markdown-wrapped)
- Missing fields are `null`, not omitted
- `total_ttc` is always `float | None`, never `str`
- Known receipt image produces all expected field keys
- Malformed Gemini response triggers retry logic

### `test_validator.py`
- `100 + 20 TVA = 120 TTC` → passes
- `100 + 20 TVA = 125 TTC` → fails, flags `total_ttc`
- `100 + 19.99 TVA = 120 TTC` → passes (within 5% tolerance)
- `null total_ht` does not trigger validation failure
- `validation_flags` is always a list, never `null`

### `test_dataset.py`
- CORU `ie` loader returns expected schema
- Handles missing fields in ground truth gracefully

### `test_metrics.py`
- Exact match handles `None` vs `null` correctly
- Arabic Unicode normalization works for hamza variants
- Date normalization handles common Arabic date formats

---

## 13. Build Order

1. Dataset exploration (`eval/dataset.py` + `test_dataset.py`)
2. Stage 1 OCR (`stages/ocr.py` + `test_ocr.py`)
3. Stage 2 Extraction (`clients/gemini.py` + `stages/extractor.py` + `test_extractor.py`)
4. Stage 3 Validation (`stages/validator.py` + `test_validator.py`)
5. LangGraph integration (`pipeline.py`)
6. Evaluation runner (`eval/runner.py`, `eval/metrics.py`, `test_metrics.py`)
7. FastAPI + Streamlit (`api/routes.py`, `dashboard/app.py`)

---

## 14. Environment

- **OS:** Windows 11, RTX 4060 8GB
- **Python:** 3.10+
- **Key packages:** paddleocr, paddlepaddle-gpu, google-generativeai, langgraph, fastapi, uvicorn, streamlit, datasets (HuggingFace), python-dotenv, langdetect, python-dateutil, Pillow, pytest
- **API key:** `GOOGLE_API_KEY` in `.env`, loaded via `python-dotenv`
- **Gemini limits:** 1500 requests/day on free tier — evaluation runner must track and throttle if needed
