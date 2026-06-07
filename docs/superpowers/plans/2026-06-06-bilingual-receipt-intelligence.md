# Bilingual Receipt Intelligence System — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build a 3-stage bilingual receipt extraction pipeline (PaddleOCR → Gemini 2.0 Flash → arithmetic validation) evaluated against the CORU dataset across 3 experimental conditions, served via FastAPI with a Streamlit evaluation + live-demo dashboard.

**Architecture:** Three sequential LangGraph nodes — OCR (PaddleOCR PP-OCRv5, RTL/LTR sorted blocks), Extraction (Gemini 2.0 Flash receives image + OCR context, returns strict JSON), Validation (four arithmetic/format checks with targeted Gemini crop-and-retry on failure). Evaluation runner compares three conditions on the CORU `ie` ground truth CSV.

**Tech Stack:** Python 3.10, conda, PaddleOCR, google-generativeai, langgraph, fastapi, streamlit, HuggingFace datasets, pytest.

---

## File Map

```
bilingual-receipt-intelligence/
├── environment.yml
├── pyproject.toml
├── .gitignore
├── .env.example
├── scripts/
│   └── explore_coru.py              # one-shot exploration script, run once in Step 1
├── src/
│   └── receipt_intelligence/
│       ├── __init__.py
│       ├── models.py                # all TypedDicts shared across the pipeline
│       ├── stages/
│       │   ├── __init__.py
│       │   ├── ocr.py               # run_ocr() + private helpers
│       │   ├── extractor.py         # extract()
│       │   └── validator.py         # validate()
│       ├── clients/
│       │   ├── __init__.py
│       │   └── gemini.py            # call_gemini(image_path, prompt) -> str
│       ├── pipeline.py              # build_pipeline(), run_pipeline()
│       ├── eval/
│       │   ├── __init__.py
│       │   ├── dataset.py           # load_coru_ie(), iter_receipt_samples()
│       │   ├── metrics.py           # normalize_arabic(), field_exact_match(), numeric_match()
│       │   └── runner.py            # run_condition_a/b/c(), write CSVs, compare()
│       ├── api/
│       │   ├── __init__.py
│       │   └── routes.py            # FastAPI app with /extract and /health
│       └── dashboard/
│           └── app.py               # Streamlit two-tab dashboard
└── tests/
    ├── conftest.py
    ├── test_ocr.py
    ├── test_extractor.py
    ├── test_validator.py
    ├── test_dataset.py
    └── test_metrics.py
```

---

## ⏸ PHASE 0: Project Setup

*No code touches pipeline logic yet — just scaffolding and the shared data model.*

---

### Task 1: Conda environment and project scaffold

**Files:**
- Create: `environment.yml`
- Create: `pyproject.toml`
- Create: `.gitignore`
- Create: `.env.example`
- Create: all `__init__.py` files
- Create: `src/receipt_intelligence/models.py`
- Create: `tests/conftest.py`
- Create: `data/samples/` and `data/results/` directories

- [ ] **Step 1: Check your CUDA version**

Run in Anaconda Prompt:
```
nvidia-smi
```
Look at the top-right "CUDA Version" field.
- CUDA 12.x → use `paddlepaddle-gpu==2.6.1.post120`
- CUDA 11.8 → use `paddlepaddle-gpu==2.6.1.post118`

Note which version you have — you will fill it in below.

- [ ] **Step 2: Create `environment.yml`**

Replace `paddlepaddle-gpu==2.6.1.post120` with the correct version from Step 1 if needed.

```yaml
name: receipt-intelligence
channels:
  - defaults
  - conda-forge
dependencies:
  - python=3.10
  - pip
  - pip:
    - paddlepaddle-gpu==2.6.1.post120
    - paddleocr>=2.8.0
    - google-generativeai>=0.8.0
    - langgraph>=0.2.0
    - langchain-core>=0.3.0
    - fastapi>=0.115.0
    - "uvicorn[standard]>=0.30.0"
    - streamlit>=1.38.0
    - datasets>=3.0.0
    - python-dotenv>=1.0.0
    - langdetect>=1.0.9
    - python-dateutil>=2.9.0
    - Pillow>=10.0.0
    - pytest>=8.0.0
    - httpx>=0.27.0
    - opencv-python-headless>=4.10.0
    - pandas>=2.0.0
```

- [ ] **Step 3: Create the conda environment**

```
conda env create -f environment.yml
conda activate receipt-intelligence
```

Expected: environment created with no errors. If PaddlePaddle GPU fails, fall back to CPU: replace `paddlepaddle-gpu==2.6.1.post120` with `paddlepaddle==2.6.1`.

- [ ] **Step 4: Create `pyproject.toml`**

```toml
[build-system]
requires = ["setuptools>=68"]
build-backend = "setuptools.backends.legacy:build"

[project]
name = "receipt-intelligence"
version = "0.1.0"
requires-python = ">=3.10"

[tool.setuptools.packages.find]
where = ["src"]
```

- [ ] **Step 5: Install the package in editable mode**

```
pip install -e .
```

Expected: `Successfully installed receipt-intelligence-0.1.0`

- [ ] **Step 6: Create `.gitignore`**

```
.env
__pycache__/
*.pyc
.pytest_cache/
data/coru_cache/
data/tmp/
data/results/
*.egg-info/
dist/
build/
```

- [ ] **Step 7: Create `.env.example`**

```
GOOGLE_API_KEY=your_key_here
```

- [ ] **Step 8: Create all package `__init__.py` files**

Create empty files at:
- `src/receipt_intelligence/__init__.py`
- `src/receipt_intelligence/stages/__init__.py`
- `src/receipt_intelligence/clients/__init__.py`
- `src/receipt_intelligence/eval/__init__.py`
- `src/receipt_intelligence/api/__init__.py`

Also create directories:
- `data/samples/`
- `data/results/`
- `data/tmp/`
- `scripts/`

- [ ] **Step 9: Create `src/receipt_intelligence/models.py`**

This is the single source of truth for all type contracts in the pipeline. Every stage imports from here.

```python
from __future__ import annotations
from typing import TypedDict


class OCRBlock(TypedDict, total=False):
    text: str
    bbox: list[float]       # [x1, y1, x2, y2], always x1<x2, y1<y2
    language: str           # "ar" | "fr" | "en"
    confidence: float       # 0.0–1.0
    reading_order: int      # assigned after RTL/LTR sorting


class LineItem(TypedDict, total=False):
    description: str
    quantity: float
    unit_price: float
    amount: float


class ExtractedReceipt(TypedDict, total=False):
    merchant_name: str | None
    date: str | None
    total_ttc: float | None
    total_ht: float | None
    tva_amount: float | None
    line_items: list[LineItem]
    payment_method: str | None
    currency: str
    language_detected: str        # "ar" | "fr" | "mixed"
    extraction_confidence: str    # "high" | "medium" | "low"


class ValidatedReceipt(TypedDict, total=False):
    data: ExtractedReceipt
    validation_flags: list[str]   # always a list, empty when clean
    validation_passed: bool


class ReceiptState(TypedDict, total=False):
    image_path: str
    ocr_blocks: list[OCRBlock]
    extracted: ExtractedReceipt
    validated: ValidatedReceipt
```

- [ ] **Step 10: Create `tests/conftest.py`**

```python
import pytest
from receipt_intelligence.models import ExtractedReceipt


@pytest.fixture
def sample_extracted(**kwargs) -> ExtractedReceipt:
    """Return a fully populated ExtractedReceipt for use in tests."""
    def _make(**overrides) -> ExtractedReceipt:
        base: ExtractedReceipt = {
            "merchant_name": None,
            "date": None,
            "total_ttc": None,
            "total_ht": None,
            "tva_amount": None,
            "line_items": [],
            "payment_method": None,
            "currency": "TND",
            "language_detected": "fr",
            "extraction_confidence": "high",
        }
        base.update(overrides)
        return base
    return _make
```

- [ ] **Step 11: Verify pytest discovers the package**

```
pytest --collect-only
```

Expected: `no tests ran` (0 errors, 0 failures — just no tests yet).

- [ ] **Step 12: Commit**

```
git init
git add environment.yml pyproject.toml .gitignore .env.example src/ tests/
git commit -m "feat: project scaffold, conda env, shared data model"
```

---

## ⏸ PHASE 1: Dataset Exploration

*Goal: understand CORU structure before writing any pipeline code. Run the exploration script, inspect output with the user, then write the loader and its tests.*

> **USER APPROVAL REQUIRED** before proceeding past this phase.

---

### Task 2: CORU dataset exploration and loader

**Files:**
- Create: `scripts/explore_coru.py`
- Create: `src/receipt_intelligence/eval/dataset.py`
- Create: `tests/test_dataset.py`

- [ ] **Step 1: Write `scripts/explore_coru.py`**

```python
"""Run once to understand CORU dataset structure. Not part of the pipeline."""
from datasets import load_dataset, get_dataset_config_names


def main() -> None:
    print("=== Available CORU configs ===")
    configs = get_dataset_config_names("abdoelsayed/CORU")
    print(configs)

    for config in configs:
        print(f"\n=== Config: {config!r} ===")
        try:
            ds = load_dataset(
                "abdoelsayed/CORU", config, trust_remote_code=True
            )
            print(f"Splits: {list(ds.keys())}")
            for split, data in ds.items():
                print(f"  [{split}] {len(data)} samples")
                print(f"  Columns: {data.column_names}")
                first = data[0]
                for k, v in first.items():
                    display = str(v)[:120] if not hasattr(v, "size") else f"<Image {v.size}>"
                    print(f"    {k}: {display}")
        except Exception as exc:
            print(f"  ERROR: {exc}")


if __name__ == "__main__":
    main()
```

- [ ] **Step 2: Run the exploration script**

```
python scripts/explore_coru.py
```

Read the output carefully. Note:
- The column names in the `ie` config (these are your ground truth field names)
- Whether there is a common ID field between `ie` and `receipt`
- The split names (`train`, `test`, `validation`, or other)
- Whether `receipt` images are PIL Images or file paths

**STOP HERE. Share the output with the user before continuing.**

- [ ] **Step 3: Write `src/receipt_intelligence/eval/dataset.py`**

Fill in the correct column names and split names based on what you saw in Step 2.
The template below uses placeholder names — replace them with actuals.

```python
"""CORU dataset access. ie subset downloaded fully; receipt images streamed."""
from __future__ import annotations

import os
from typing import Iterator

import PIL.Image
from datasets import Dataset, load_dataset


# Replace "train" with the correct split name if different
_IE_SPLIT = "train"
_RECEIPT_SPLIT = "train"
_CACHE_DIR = "data/coru_cache"


def load_coru_ie() -> Dataset:
    """Download and cache the CORU ie (information extraction) subset."""
    ds = load_dataset(
        "abdoelsayed/CORU",
        "ie",
        trust_remote_code=True,
        cache_dir=_CACHE_DIR,
    )
    return ds[_IE_SPLIT]


def iter_receipt_samples(
    n: int | None = None,
    tmp_dir: str = "data/tmp",
) -> Iterator[tuple[dict, str]]:
    """Yield (ie_ground_truth_dict, local_image_path) pairs from CORU.

    Downloads ie subset fully; streams receipt images one at a time.
    Images are saved to tmp_dir and must be cleaned up by the caller.
    """
    ie_ds = load_coru_ie()
    receipt_ds = load_dataset(
        "abdoelsayed/CORU",
        "receipt",
        split=_RECEIPT_SPLIT,
        streaming=True,
        trust_remote_code=True,
    )

    os.makedirs(tmp_dir, exist_ok=True)
    count = 0

    for ie_sample, receipt_sample in zip(ie_ds, receipt_ds):
        if n is not None and count >= n:
            break

        img: PIL.Image.Image = receipt_sample["image"]
        img_path = os.path.join(tmp_dir, f"receipt_{count:05d}.jpg")
        img.convert("RGB").save(img_path, "JPEG")

        yield dict(ie_sample), img_path
        # Caller is responsible for deleting img_path after use.
        # The evaluation runner deletes each file immediately after processing.
        count += 1
```

- [ ] **Step 4: Write `tests/test_dataset.py`**

```python
import pytest
from receipt_intelligence.eval.dataset import load_coru_ie


def test_load_coru_ie_returns_dataset():
    ds = load_coru_ie()
    assert len(ds) > 0


def test_coru_ie_has_expected_columns():
    ds = load_coru_ie()
    sample = ds[0]
    # Update this list after running explore_coru.py to match actual column names
    required_keys = {"merchant_name", "date", "total"}
    assert required_keys.issubset(set(sample.keys())), (
        f"Missing columns. Got: {list(sample.keys())}"
    )


def test_coru_ie_sample_has_no_required_key_missing():
    ds = load_coru_ie()
    # Verify at least the first 10 samples load without error
    for i in range(min(10, len(ds))):
        sample = ds[i]
        assert isinstance(sample, dict)


def test_iter_receipt_samples_yields_pairs(tmp_path):
    from receipt_intelligence.eval.dataset import iter_receipt_samples
    import os

    pairs = list(iter_receipt_samples(n=2, tmp_dir=str(tmp_path)))
    assert len(pairs) == 2
    for gt, img_path in pairs:
        assert isinstance(gt, dict)
        assert os.path.exists(img_path)
```

- [ ] **Step 5: Run tests (expect failures until column names are filled in)**

```
pytest tests/test_dataset.py -v
```

Update `test_coru_ie_has_expected_columns` with the real column names from Step 2, then run again until all pass.

- [ ] **Step 6: Commit**

```
git add scripts/explore_coru.py src/receipt_intelligence/eval/dataset.py tests/test_dataset.py
git commit -m "feat: CORU dataset loader and exploration script"
```

---

## ⏸ PHASE 2: Stage 1 — OCR

> **USER APPROVAL REQUIRED** before proceeding past this phase.

---

### Task 3: OCR helper functions (no GPU required to test)

These private helpers contain the sorting and normalization logic. They operate on plain data structures, so tests run without PaddleOCR or any images.

**Files:**
- Create: `src/receipt_intelligence/stages/ocr.py` (helpers only, no PaddleOCR import yet)
- Create: `tests/test_ocr.py` (helpers section)

- [ ] **Step 1: Write failing tests for `_normalize_bbox`**

```python
# tests/test_ocr.py
from receipt_intelligence.stages.ocr import _normalize_bbox, _detect_language, _sort_blocks
from receipt_intelligence.models import OCRBlock


def test_normalize_bbox_produces_x1_less_than_x2():
    # PaddleOCR returns 4 corner points [[x,y], ...]
    points = [[200.0, 10.0], [100.0, 10.0], [100.0, 30.0], [200.0, 30.0]]
    x1, y1, x2, y2 = _normalize_bbox(points)
    assert x1 < x2
    assert y1 < y2


def test_normalize_bbox_values_correct():
    points = [[50.0, 20.0], [150.0, 20.0], [150.0, 40.0], [50.0, 40.0]]
    result = _normalize_bbox(points)
    assert result == [50.0, 20.0, 150.0, 40.0]
```

- [ ] **Step 2: Run tests to verify they fail**

```
pytest tests/test_ocr.py::test_normalize_bbox_produces_x1_less_than_x2 tests/test_ocr.py::test_normalize_bbox_values_correct -v
```

Expected: `ImportError` or `ModuleNotFoundError` — `ocr.py` doesn't exist yet.

- [ ] **Step 3: Implement `_normalize_bbox` in `src/receipt_intelligence/stages/ocr.py`**

```python
"""Stage 1: OCR using PaddleOCR with RTL/LTR reading order correction."""
from __future__ import annotations

from langdetect import detect, LangDetectException
from langdetect import DetectorFactory

from receipt_intelligence.models import OCRBlock

DetectorFactory.seed = 0  # make langdetect deterministic


def _normalize_bbox(points: list[list[float]]) -> list[float]:
    """Convert PaddleOCR 4-corner bbox to [x1, y1, x2, y2]."""
    xs = [p[0] for p in points]
    ys = [p[1] for p in points]
    return [min(xs), min(ys), max(xs), max(ys)]


def _detect_language(text: str) -> str:
    """Return 'ar', 'fr', or 'en'. Defaults to 'fr' when uncertain."""
    stripped = text.strip()
    if not stripped:
        return "fr"
    arabic_count = sum(1 for c in stripped if "؀" <= c <= "ۿ")
    if arabic_count / len(stripped) > 0.3:
        return "ar"
    try:
        lang = detect(stripped)
        return lang if lang in ("fr", "en", "ar") else "fr"
    except LangDetectException:
        return "fr"


def _sort_blocks(blocks: list[OCRBlock]) -> list[OCRBlock]:
    """Sort OCR blocks into reading order: top-to-bottom rows,
    Arabic blocks RTL (descending x1) and others LTR (ascending x1)."""
    if not blocks:
        return blocks

    heights = [b["bbox"][3] - b["bbox"][1] for b in blocks]
    avg_height = sum(heights) / len(heights)
    row_threshold = max(avg_height * 0.5, 5.0)

    # Sort by top edge
    by_top = sorted(blocks, key=lambda b: b["bbox"][1])

    # Group into rows
    rows: list[list[OCRBlock]] = []
    current_row: list[OCRBlock] = [by_top[0]]
    for block in by_top[1:]:
        if block["bbox"][1] - current_row[0]["bbox"][1] <= row_threshold:
            current_row.append(block)
        else:
            rows.append(current_row)
            current_row = [block]
    rows.append(current_row)

    result: list[OCRBlock] = []
    for row in rows:
        ar = sorted(
            [b for b in row if b["language"] == "ar"],
            key=lambda b: b["bbox"][0],
            reverse=True,   # RTL: rightmost first
        )
        other = sorted(
            [b for b in row if b["language"] != "ar"],
            key=lambda b: b["bbox"][0],  # LTR: leftmost first
        )
        result.extend(ar + other)

    return result
```

- [ ] **Step 4: Run helper tests — expect them to pass now**

```
pytest tests/test_ocr.py::test_normalize_bbox_produces_x1_less_than_x2 tests/test_ocr.py::test_normalize_bbox_values_correct -v
```

Expected: 2 passed.

- [ ] **Step 5: Write and run remaining helper tests**

Add to `tests/test_ocr.py`:

```python
def test_detect_language_arabic():
    assert _detect_language("مرحبا بكم في السوق") == "ar"


def test_detect_language_french():
    assert _detect_language("TOTAL TTC") == "fr"


def test_detect_language_empty_string():
    assert _detect_language("") == "fr"


def _make_block(text: str, x1: float, y1: float, x2: float, y2: float, lang: str) -> OCRBlock:
    return {
        "text": text,
        "bbox": [x1, y1, x2, y2],
        "language": lang,
        "confidence": 0.95,
        "reading_order": 0,
    }


def test_arabic_blocks_ordered_rtl():
    blocks = [
        _make_block("كلمة", 10.0, 10.0, 90.0, 30.0, "ar"),   # x1=10, left side
        _make_block("اخرى", 100.0, 10.0, 200.0, 30.0, "ar"),  # x1=100, right side
    ]
    sorted_blocks = _sort_blocks(blocks)
    # RTL: rightmost (x1=100) must come first
    assert sorted_blocks[0]["text"] == "اخرى"
    assert sorted_blocks[1]["text"] == "كلمة"


def test_french_blocks_ordered_ltr():
    blocks = [
        _make_block("120.00", 210.0, 10.0, 300.0, 30.0, "fr"),  # right
        _make_block("TOTAL", 10.0, 10.0, 100.0, 30.0, "fr"),    # left
    ]
    sorted_blocks = _sort_blocks(blocks)
    # LTR: leftmost (x1=10) must come first
    assert sorted_blocks[0]["text"] == "TOTAL"
    assert sorted_blocks[1]["text"] == "120.00"


def test_mixed_receipt_keeps_both_languages():
    blocks = [
        _make_block("السوق", 100.0, 10.0, 200.0, 30.0, "ar"),
        _make_block("TOTAL", 10.0, 50.0, 100.0, 70.0, "fr"),
    ]
    sorted_blocks = _sort_blocks(blocks)
    langs = [b["language"] for b in sorted_blocks]
    assert "ar" in langs
    assert "fr" in langs
```

```
pytest tests/test_ocr.py -v
```

Expected: all pass.

- [ ] **Step 6: Commit**

```
git add src/receipt_intelligence/stages/ocr.py tests/test_ocr.py
git commit -m "feat: OCR helper functions with RTL/LTR sorting, all tests pass"
```

---

### Task 4: Full `run_ocr` function with PaddleOCR

**Files:**
- Modify: `src/receipt_intelligence/stages/ocr.py` (add `run_ocr` and `_get_ocr_engine`)
- Modify: `tests/test_ocr.py` (add integration tests requiring Pillow but not GPU)

- [ ] **Step 1: Write failing test for blurry/blank image**

Add to `tests/test_ocr.py`:

```python
import os
import PIL.Image


def test_blank_image_returns_list_without_crashing(tmp_path):
    img = PIL.Image.new("RGB", (200, 100), color=(240, 240, 240))
    img_path = str(tmp_path / "blank.jpg")
    img.save(img_path)

    from receipt_intelligence.stages.ocr import run_ocr
    result = run_ocr(img_path)
    assert isinstance(result, list)


def test_run_ocr_bbox_format(tmp_path):
    img = PIL.Image.new("RGB", (200, 100), color=(240, 240, 240))
    img_path = str(tmp_path / "blank.jpg")
    img.save(img_path)

    from receipt_intelligence.stages.ocr import run_ocr
    result = run_ocr(img_path)
    for block in result:
        x1, y1, x2, y2 = block["bbox"]
        assert x1 < x2, f"x1 ({x1}) must be < x2 ({x2})"
        assert y1 < y2, f"y1 ({y1}) must be < y2 ({y2})"
```

- [ ] **Step 2: Run tests — expect failure**

```
pytest tests/test_ocr.py::test_blank_image_returns_list_without_crashing -v
```

Expected: `ImportError` — `run_ocr` not defined yet.

- [ ] **Step 3: Add `run_ocr` and `_get_ocr_engine` to `src/receipt_intelligence/stages/ocr.py`**

Add these functions after the existing helpers:

```python
from paddleocr import PaddleOCR

_ocr_engine: PaddleOCR | None = None


def _get_ocr_engine() -> PaddleOCR:
    global _ocr_engine
    if _ocr_engine is None:
        _ocr_engine = PaddleOCR(
            use_angle_cls=True,
            lang="arabic",
            use_gpu=True,
            show_log=False,
        )
    return _ocr_engine


def run_ocr(image_path: str) -> list[OCRBlock]:
    """Run PaddleOCR on image_path and return RTL/LTR-sorted OCRBlocks.

    Returns an empty list for blank or unreadable images.
    """
    engine = _get_ocr_engine()
    raw = engine.ocr(image_path, cls=True)

    if not raw or raw[0] is None:
        return []

    blocks: list[OCRBlock] = []
    for item in raw[0]:
        bbox_points, (text, confidence) = item
        bbox = _normalize_bbox(bbox_points)
        language = _detect_language(text)
        blocks.append({
            "text": text,
            "bbox": bbox,
            "language": language,
            "confidence": float(confidence),
            "reading_order": 0,
        })

    sorted_blocks = _sort_blocks(blocks)
    for i, block in enumerate(sorted_blocks):
        block["reading_order"] = i

    return sorted_blocks
```

- [ ] **Step 4: Run integration tests**

```
pytest tests/test_ocr.py -v
```

Expected: all pass. The blank-image test confirms PaddleOCR doesn't crash on empty input.

- [ ] **Step 5: Manually test on a real receipt sample**

```python
# Run this in a Python REPL after `conda activate receipt-intelligence`
from receipt_intelligence.stages.ocr import run_ocr
blocks = run_ocr("data/samples/your_receipt.jpg")
for b in blocks:
    print(b["reading_order"], b["language"], b["confidence"]:.2f, b["text"])
```

Share the output with the user before proceeding.

- [ ] **Step 6: Commit**

```
git add src/receipt_intelligence/stages/ocr.py tests/test_ocr.py
git commit -m "feat: run_ocr with PaddleOCR, singleton engine, reading order"
```

---

## ⏸ PHASE 3: Stage 2 — Extraction

> **USER APPROVAL REQUIRED** before proceeding past this phase.
> At this point the user needs a `GOOGLE_API_KEY`. They can get one free at https://aistudio.google.com/app/apikey — no credit card required.
> After getting the key: create a `.env` file with `GOOGLE_API_KEY=their_key_here`.

---

### Task 5: Gemini client

**Files:**
- Create: `src/receipt_intelligence/clients/gemini.py`

No tests for the client directly — it is a thin wrapper around the Google API. The extractor tests (Task 6) mock it.

- [ ] **Step 1: Create `.env` file**

```
GOOGLE_API_KEY=paste_your_key_here
```

- [ ] **Step 2: Create `src/receipt_intelligence/clients/gemini.py`**

```python
"""Gemini 2.0 Flash client. Thin wrapper — only call_gemini() is public."""
from __future__ import annotations

import os
from pathlib import Path

import google.generativeai as genai
import PIL.Image
from dotenv import load_dotenv

load_dotenv()

genai.configure(api_key=os.environ["GOOGLE_API_KEY"])
_model = genai.GenerativeModel("gemini-2.0-flash")


def call_gemini(image_path: str, prompt: str) -> str:
    """Send image + text prompt to Gemini 2.0 Flash. Returns raw response text."""
    img = PIL.Image.open(image_path).convert("RGB")
    response = _model.generate_content([prompt, img])
    return response.text
```

- [ ] **Step 3: Smoke-test the client**

```python
# Run in REPL:
from receipt_intelligence.clients.gemini import call_gemini
text = call_gemini("data/samples/your_receipt.jpg", "What text do you see on this receipt?")
print(text)
```

Expected: Gemini returns a description of the receipt. Share the result with the user.

- [ ] **Step 4: Commit**

```
git add src/receipt_intelligence/clients/gemini.py .env.example
git commit -m "feat: Gemini 2.0 Flash client"
```

---

### Task 6: Stage 2 extractor

**Files:**
- Create: `src/receipt_intelligence/stages/extractor.py`
- Create: `tests/test_extractor.py`

- [ ] **Step 1: Write failing tests**

```python
# tests/test_extractor.py
import json
from unittest.mock import patch

import pytest

from receipt_intelligence.stages.extractor import extract
from receipt_intelligence.models import OCRBlock


def _mock_gemini(return_value: str):
    return patch("receipt_intelligence.stages.extractor.call_gemini", return_value=return_value)


_VALID_JSON = json.dumps({
    "merchant_name": "Carrefour Tunis",
    "date": "2024-03-15",
    "total_ttc": 120.0,
    "total_ht": 100.0,
    "tva_amount": 20.0,
    "line_items": [
        {"description": "Pain", "quantity": 2.0, "unit_price": 1.5, "amount": 3.0}
    ],
    "payment_method": "cash",
    "currency": "TND",
    "language_detected": "fr",
    "extraction_confidence": "high",
})


def test_output_is_dict():
    with _mock_gemini(_VALID_JSON):
        result = extract("dummy.jpg", [])
    assert isinstance(result, dict)


def test_all_required_keys_present():
    with _mock_gemini(_VALID_JSON):
        result = extract("dummy.jpg", [])
    required = {
        "merchant_name", "date", "total_ttc", "total_ht", "tva_amount",
        "line_items", "payment_method", "currency",
        "language_detected", "extraction_confidence",
    }
    assert required.issubset(set(result.keys()))


def test_total_ttc_is_float_or_none():
    with _mock_gemini(_VALID_JSON):
        result = extract("dummy.jpg", [])
    assert isinstance(result["total_ttc"], (float, type(None)))


def test_missing_fields_are_null_not_omitted():
    sparse = json.dumps({
        "merchant_name": None,
        "date": None,
        "total_ttc": None,
        "total_ht": None,
        "tva_amount": None,
        "line_items": [],
        "payment_method": None,
        "currency": "TND",
        "language_detected": "fr",
        "extraction_confidence": "low",
    })
    with _mock_gemini(sparse):
        result = extract("dummy.jpg", [])
    assert result["merchant_name"] is None
    assert result["total_ttc"] is None
    assert "total_ttc" in result


def test_markdown_wrapped_json_is_handled():
    wrapped = f"```json\n{_VALID_JSON}\n```"
    with _mock_gemini(wrapped):
        result = extract("dummy.jpg", [])
    assert result["total_ttc"] == 120.0


def test_malformed_json_returns_all_null():
    with _mock_gemini("This is not JSON at all."):
        result = extract("dummy.jpg", [])
    assert result["extraction_confidence"] == "low"
    assert result["total_ttc"] is None


def test_total_ttc_string_coerced_to_float():
    """Gemini sometimes returns numbers as strings — we must coerce."""
    stringy = json.dumps({**json.loads(_VALID_JSON), "total_ttc": "120.0"})
    with _mock_gemini(stringy):
        result = extract("dummy.jpg", [])
    assert isinstance(result["total_ttc"], float)
    assert result["total_ttc"] == 120.0
```

- [ ] **Step 2: Run to verify failures**

```
pytest tests/test_extractor.py -v
```

Expected: all fail with `ImportError`.

- [ ] **Step 3: Create `src/receipt_intelligence/stages/extractor.py`**

```python
"""Stage 2: Structured extraction via Gemini 2.0 Flash."""
from __future__ import annotations

import json
import re

from receipt_intelligence.clients.gemini import call_gemini
from receipt_intelligence.models import ExtractedReceipt, LineItem, OCRBlock

_EXTRACT_PROMPT_TEMPLATE = """\
You are a receipt data extraction system. Extract structured data from this receipt image.

OCR text blocks (format: [Block N | language | confidence] text):
{ocr_text}

Return ONLY a valid JSON object with exactly these fields. Use null for missing or unclear fields:
{{
  "merchant_name": string or null,
  "date": string or null,
  "total_ttc": number or null,
  "total_ht": number or null,
  "tva_amount": number or null,
  "line_items": [{{"description": string, "quantity": number, "unit_price": number, "amount": number}}],
  "payment_method": string or null,
  "currency": string,
  "language_detected": "ar" or "fr" or "mixed",
  "extraction_confidence": "high" or "medium" or "low"
}}

Rules:
- total_ttc, total_ht, tva_amount must be numbers (float), never strings
- line_items is [] if no items found
- currency defaults to "TND" if not specified on the receipt
- Return ONLY the JSON object. No markdown. No code blocks. No explanation.\
"""

_RETRY_PREFIX = (
    "Your previous response was not valid JSON. "
    "Return ONLY the raw JSON object, no markdown, no explanation.\n\n"
)


def _format_ocr_blocks(blocks: list[OCRBlock]) -> str:
    return "\n".join(
        f"[Block {b['reading_order']} | {b['language']} | conf={b['confidence']:.2f}] {b['text']}"
        for b in blocks
    )


def _strip_markdown(text: str) -> str:
    text = re.sub(r"^```(?:json)?\s*", "", text.strip())
    text = re.sub(r"\s*```$", "", text.strip())
    return text.strip()


def _to_float(value: object) -> float | None:
    if value is None:
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _build_line_item(item: dict) -> LineItem:
    return {
        "description": str(item.get("description", "")),
        "quantity": _to_float(item.get("quantity")) or 0.0,
        "unit_price": _to_float(item.get("unit_price")) or 0.0,
        "amount": _to_float(item.get("amount")) or 0.0,
    }


def _build_receipt(data: dict) -> ExtractedReceipt:
    return {
        "merchant_name": data.get("merchant_name"),
        "date": data.get("date"),
        "total_ttc": _to_float(data.get("total_ttc")),
        "total_ht": _to_float(data.get("total_ht")),
        "tva_amount": _to_float(data.get("tva_amount")),
        "line_items": [_build_line_item(i) for i in data.get("line_items", [])],
        "payment_method": data.get("payment_method"),
        "currency": data.get("currency", "TND"),
        "language_detected": data.get("language_detected", "fr"),
        "extraction_confidence": data.get("extraction_confidence", "low"),
    }


def _empty_receipt() -> ExtractedReceipt:
    return {
        "merchant_name": None,
        "date": None,
        "total_ttc": None,
        "total_ht": None,
        "tva_amount": None,
        "line_items": [],
        "payment_method": None,
        "currency": "TND",
        "language_detected": "fr",
        "extraction_confidence": "low",
    }


def extract(image_path: str, ocr_blocks: list[OCRBlock]) -> ExtractedReceipt:
    """Extract structured receipt data using Gemini 2.0 Flash.

    Retries once on malformed JSON. Returns all-null receipt on second failure.
    """
    ocr_text = _format_ocr_blocks(ocr_blocks) if ocr_blocks else "(no OCR blocks available)"
    prompt = _EXTRACT_PROMPT_TEMPLATE.format(ocr_text=ocr_text)

    for attempt in range(2):
        effective_prompt = (_RETRY_PREFIX + prompt) if attempt > 0 else prompt
        raw = call_gemini(image_path, effective_prompt)
        try:
            data = json.loads(_strip_markdown(raw))
            return _build_receipt(data)
        except (json.JSONDecodeError, ValueError):
            continue

    return _empty_receipt()
```

- [ ] **Step 4: Run tests — expect all to pass**

```
pytest tests/test_extractor.py -v
```

Expected: 7 passed.

- [ ] **Step 5: Manual test on 5 real receipt images**

```python
from receipt_intelligence.eval.dataset import iter_receipt_samples
from receipt_intelligence.stages.ocr import run_ocr
from receipt_intelligence.stages.extractor import extract
import json

for gt, img_path in iter_receipt_samples(n=5):
    blocks = run_ocr(img_path)
    result = extract(img_path, blocks)
    print("GT:", {k: gt.get(k) for k in ["merchant_name", "date", "total"]})
    print("EX:", {k: result.get(k) for k in ["merchant_name", "date", "total_ttc"]})
    print("---")
```

Share output with the user before proceeding.

- [ ] **Step 6: Commit**

```
git add src/receipt_intelligence/stages/extractor.py tests/test_extractor.py
git commit -m "feat: Stage 2 extraction via Gemini 2.0 Flash, with JSON retry"
```

---

## ⏸ PHASE 4: Stage 3 — Validation

> **USER APPROVAL REQUIRED** before proceeding past this phase.

---

### Task 7: Arithmetic validator with targeted retry

**Files:**
- Create: `src/receipt_intelligence/stages/validator.py`
- Create: `tests/test_validator.py`

- [ ] **Step 1: Write failing tests**

```python
# tests/test_validator.py
from unittest.mock import patch

import pytest

from receipt_intelligence.stages.validator import validate
from receipt_intelligence.models import ExtractedReceipt


def _make(
    total_ttc=None, total_ht=None, tva_amount=None,
    line_items=None, date=None,
) -> ExtractedReceipt:
    return {
        "merchant_name": None,
        "date": date,
        "total_ttc": total_ttc,
        "total_ht": total_ht,
        "tva_amount": tva_amount,
        "line_items": line_items or [],
        "payment_method": None,
        "currency": "TND",
        "language_detected": "fr",
        "extraction_confidence": "high",
    }


def test_correct_totals_pass():
    ext = _make(total_ttc=120.0, total_ht=100.0, tva_amount=20.0)
    result = validate("dummy.jpg", ext, [])
    assert result["validation_passed"] is True
    assert result["validation_flags"] == []


def test_mismatched_totals_flagged():
    ext = _make(total_ttc=125.0, total_ht=100.0, tva_amount=20.0)
    with patch("receipt_intelligence.stages.validator.call_gemini", return_value="125.0"):
        result = validate("dummy.jpg", ext, [])
    assert any("total_mismatch" in f for f in result["validation_flags"])


def test_within_tolerance_passes():
    # 100 + 19.99 = 119.99, expected 120.0 — delta 0.01, within 5% of 120
    ext = _make(total_ttc=120.0, total_ht=100.0, tva_amount=19.99)
    result = validate("dummy.jpg", ext, [])
    assert result["validation_passed"] is True


def test_null_total_ht_skips_arithmetic_check():
    ext = _make(total_ttc=120.0, total_ht=None, tva_amount=20.0)
    result = validate("dummy.jpg", ext, [])
    assert result["validation_passed"] is True


def test_null_total_ttc_skips_arithmetic_check():
    ext = _make(total_ttc=None, total_ht=100.0, tva_amount=20.0)
    result = validate("dummy.jpg", ext, [])
    assert result["validation_passed"] is True


def test_validation_flags_always_list():
    ext = _make(total_ttc=120.0, total_ht=100.0, tva_amount=20.0)
    result = validate("dummy.jpg", ext, [])
    assert isinstance(result["validation_flags"], list)


def test_line_item_sum_mismatch_flagged():
    items = [
        {"description": "A", "quantity": 1.0, "unit_price": 50.0, "amount": 50.0},
        {"description": "B", "quantity": 1.0, "unit_price": 40.0, "amount": 40.0},
    ]
    # sum = 90, total_ht = 100 → mismatch
    ext = _make(total_ttc=120.0, total_ht=100.0, tva_amount=20.0, line_items=items)
    with patch("receipt_intelligence.stages.validator.call_gemini", return_value="100.0"):
        result = validate("dummy.jpg", ext, [])
    assert any("line_item_sum" in f for f in result["validation_flags"])


def test_invalid_date_flagged():
    ext = _make(date="not-a-date")
    result = validate("dummy.jpg", ext, [])
    assert any("invalid_date" in f for f in result["validation_flags"])


def test_valid_date_passes():
    ext = _make(date="2024-03-15")
    result = validate("dummy.jpg", ext, [])
    assert not any("invalid_date" in f for f in result["validation_flags"])
```

- [ ] **Step 2: Run to verify all fail**

```
pytest tests/test_validator.py -v
```

Expected: all fail with `ImportError`.

- [ ] **Step 3: Create `src/receipt_intelligence/stages/validator.py`**

```python
"""Stage 3: Arithmetic validation with targeted Gemini crop-and-retry."""
from __future__ import annotations

import os
import tempfile

import PIL.Image
from dateutil import parser as date_parser

from receipt_intelligence.clients.gemini import call_gemini
from receipt_intelligence.models import ExtractedReceipt, OCRBlock, ValidatedReceipt

_TOLERANCE = 0.05


def _to_float(value: object) -> float | None:
    if value is None:
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _within_tolerance(a: float, b: float, tolerance: float = _TOLERANCE) -> bool:
    base = abs(b) if b != 0 else abs(a)
    return abs(a - b) <= tolerance * base if base > 0 else a == b


def _crop_and_ask(
    image_path: str,
    ocr_blocks: list[OCRBlock],
    keywords: list[str],
    question: str,
) -> float | None:
    """Crop the image region containing keyword blocks, ask Gemini a specific question."""
    relevant = [
        b for b in ocr_blocks
        if any(kw in b["text"].lower() for kw in keywords)
    ]

    if relevant:
        x1 = min(b["bbox"][0] for b in relevant) - 10
        y1 = min(b["bbox"][1] for b in relevant) - 10
        x2 = max(b["bbox"][2] for b in relevant) + 10
        y2 = max(b["bbox"][3] for b in relevant) + 10

        img = PIL.Image.open(image_path).convert("RGB")
        w, h = img.size
        cropped = img.crop((max(0, x1), max(0, y1), min(w, x2), min(h, y2)))
        source_path = tempfile.mktemp(suffix=".jpg")
        cropped.save(source_path)
    else:
        source_path = image_path

    try:
        raw = call_gemini(source_path, question)
        return _to_float(raw.strip().replace(",", "."))
    except Exception:
        return None
    finally:
        if source_path != image_path and os.path.exists(source_path):
            os.unlink(source_path)


def validate(
    image_path: str,
    extracted: ExtractedReceipt,
    ocr_blocks: list[OCRBlock],
) -> ValidatedReceipt:
    """Run four validation checks. Retry failed numeric fields via targeted Gemini query."""
    flags: list[str] = []
    data = dict(extracted)  # work on a mutable copy

    # Check 1: total_ttc ≈ total_ht + tva_amount
    ttc = data.get("total_ttc")
    ht = data.get("total_ht")
    tva = data.get("tva_amount")
    if ttc is not None and ht is not None and tva is not None:
        expected = ht + tva
        if not _within_tolerance(ttc, expected):
            corrected = _crop_and_ask(
                image_path, ocr_blocks,
                keywords=["total", "ttc", "مجموع"],
                question=(
                    "What is the total TTC (total including tax) amount on this receipt? "
                    "Return ONLY a number. No currency symbol. No text."
                ),
            )
            if corrected is not None and _within_tolerance(corrected, expected):
                data["total_ttc"] = corrected
                flags.append(f"total_mismatch: corrected {ttc} → {corrected}")
            else:
                flags.append(
                    f"total_mismatch: expected {expected:.2f} (ht+tva), got {ttc:.2f}"
                )

    # Check 2: sum of line_item.amount ≈ total_ht
    items = data.get("line_items", [])
    ht = data.get("total_ht")
    if items and ht is not None:
        item_sum = sum(i.get("amount", 0.0) for i in items)
        if not _within_tolerance(item_sum, ht):
            flags.append(
                f"line_item_sum: sum {item_sum:.2f} ≠ total_ht {ht:.2f}"
            )

    # Check 3: date is parseable
    date_str = data.get("date")
    if date_str is not None:
        try:
            date_parser.parse(str(date_str))
        except (ValueError, OverflowError):
            flags.append(f"invalid_date: {date_str!r}")

    # Check 4: total_ttc is positive
    ttc = data.get("total_ttc")
    if ttc is not None and ttc <= 0:
        flags.append(f"nonpositive_total: {ttc}")

    return {
        "data": data,
        "validation_flags": flags,
        "validation_passed": len(flags) == 0,
    }
```

- [ ] **Step 4: Run tests — expect all to pass**

```
pytest tests/test_validator.py -v
```

Expected: all pass.

- [ ] **Step 5: Commit**

```
git add src/receipt_intelligence/stages/validator.py tests/test_validator.py
git commit -m "feat: Stage 3 validator with arithmetic checks and targeted retry"
```

---

## ⏸ PHASE 5: LangGraph Pipeline

> **USER APPROVAL REQUIRED** before proceeding past this phase.

---

### Task 8: Wire stages into LangGraph

**Files:**
- Create: `src/receipt_intelligence/pipeline.py`

- [ ] **Step 1: Create `src/receipt_intelligence/pipeline.py`**

```python
"""LangGraph pipeline: ocr_node → extraction_node → validation_node."""
from __future__ import annotations

from langgraph.graph import END, START, StateGraph

from receipt_intelligence.models import ReceiptState, ValidatedReceipt
from receipt_intelligence.stages.extractor import extract
from receipt_intelligence.stages.ocr import run_ocr
from receipt_intelligence.stages.validator import validate


def _ocr_node(state: ReceiptState) -> dict:
    return {"ocr_blocks": run_ocr(state["image_path"])}


def _extraction_node(state: ReceiptState) -> dict:
    return {"extracted": extract(state["image_path"], state["ocr_blocks"])}


def _validation_node(state: ReceiptState) -> dict:
    return {
        "validated": validate(
            state["image_path"],
            state["extracted"],
            state["ocr_blocks"],
        )
    }


def build_pipeline():
    """Compile and return the LangGraph pipeline. Call once at startup."""
    graph = StateGraph(ReceiptState)
    graph.add_node("ocr", _ocr_node)
    graph.add_node("extract", _extraction_node)
    graph.add_node("validate", _validation_node)
    graph.add_edge(START, "ocr")
    graph.add_edge("ocr", "extract")
    graph.add_edge("extract", "validate")
    graph.add_edge("validate", END)
    return graph.compile()


def run_pipeline(image_path: str) -> ValidatedReceipt:
    """Run the full pipeline on a single receipt image."""
    pipeline = build_pipeline()
    final = pipeline.invoke({"image_path": image_path})
    return final["validated"]
```

- [ ] **Step 2: Integration test in REPL**

```python
from receipt_intelligence.pipeline import run_pipeline
result = run_pipeline("data/samples/your_receipt.jpg")
print(result["data"])
print("Flags:", result["validation_flags"])
print("Passed:", result["validation_passed"])
```

Expected: structured JSON output with validation result. Share with user.

- [ ] **Step 3: Commit**

```
git add src/receipt_intelligence/pipeline.py
git commit -m "feat: LangGraph pipeline wiring all three stages"
```

---

## ⏸ PHASE 6: Evaluation

> **USER APPROVAL REQUIRED** before proceeding past this phase.

---

### Task 9: Evaluation metrics

**Files:**
- Create: `src/receipt_intelligence/eval/metrics.py`
- Create: `tests/test_metrics.py`

- [ ] **Step 1: Write failing tests**

```python
# tests/test_metrics.py
from receipt_intelligence.eval.metrics import (
    normalize_arabic,
    field_exact_match,
    numeric_match,
    normalize_date,
)


def test_normalize_arabic_removes_tatweel():
    assert normalize_arabic("كـتـاب") == "كتاب"


def test_normalize_arabic_normalizes_hamza():
    assert normalize_arabic("إنسان") == "انسان"
    assert normalize_arabic("أحمد") == "احمد"


def test_normalize_arabic_removes_diacritics():
    assert normalize_arabic("مَرْحَبًا") == "مرحبا"


def test_field_exact_match_both_none():
    assert field_exact_match(None, None) is True


def test_field_exact_match_one_none():
    assert field_exact_match("Carrefour", None) is False
    assert field_exact_match(None, "Carrefour") is False


def test_field_exact_match_arabic_normalizes():
    assert field_exact_match("إنسان", "انسان", is_arabic=True) is True


def test_numeric_match_within_tolerance():
    assert numeric_match(120.0, 120.0) is True
    assert numeric_match(120.0, 119.5) is True   # 0.4% off, within 1%
    assert numeric_match(120.0, 118.0) is False  # 1.67% off


def test_numeric_match_both_none():
    assert numeric_match(None, None) is True


def test_numeric_match_one_none():
    assert numeric_match(None, 120.0) is False


def test_normalize_date_valid():
    d = normalize_date("2024-03-15")
    assert d is not None
    assert d.year == 2024 and d.month == 3 and d.day == 15


def test_normalize_date_invalid():
    assert normalize_date("not-a-date") is None


def test_normalize_date_none_input():
    assert normalize_date(None) is None
```

- [ ] **Step 2: Run to verify failures**

```
pytest tests/test_metrics.py -v
```

Expected: all fail with `ImportError`.

- [ ] **Step 3: Create `src/receipt_intelligence/eval/metrics.py`**

```python
"""Field-level evaluation metrics with Arabic Unicode normalization."""
from __future__ import annotations

import re
from datetime import date

from dateutil import parser as date_parser


def normalize_arabic(text: str) -> str:
    """Strip tatweel, normalize hamza variants, remove diacritics."""
    text = text.replace("ـ", "")                    # tatweel
    text = re.sub("[إأآا]", "ا", text)                   # hamza → plain alef
    text = re.sub("[ً-ٰٟ]", "", text)    # diacritics / harakat
    return text.strip()


def field_exact_match(
    predicted: str | None,
    ground_truth: str | None,
    is_arabic: bool = False,
) -> bool:
    if predicted is None and ground_truth is None:
        return True
    if predicted is None or ground_truth is None:
        return False
    p = normalize_arabic(predicted) if is_arabic else predicted.strip()
    g = normalize_arabic(ground_truth) if is_arabic else ground_truth.strip()
    return p == g


def numeric_match(
    predicted: float | None,
    ground_truth: float | None,
    tolerance: float = 0.01,
) -> bool:
    if predicted is None and ground_truth is None:
        return True
    if predicted is None or ground_truth is None:
        return False
    if ground_truth == 0:
        return predicted == 0
    return abs(predicted - ground_truth) / abs(ground_truth) <= tolerance


def normalize_date(date_str: str | None) -> date | None:
    if date_str is None:
        return None
    try:
        return date_parser.parse(str(date_str)).date()
    except (ValueError, OverflowError, TypeError):
        return None


def evaluate_receipt(
    predicted: dict,
    ground_truth: dict,
    language: str = "fr",
) -> dict[str, bool]:
    """Compare one extracted receipt against ground truth.

    Returns a dict of field_name → bool (match or not).
    Adapt ground_truth field names to match CORU ie column names after Step 1 exploration.
    """
    is_arabic = language == "ar"

    merchant_match = field_exact_match(
        predicted.get("merchant_name"),
        ground_truth.get("merchant_name"),
        is_arabic=is_arabic,
    )

    pred_date = normalize_date(predicted.get("date"))
    gt_date = normalize_date(ground_truth.get("date"))
    date_match = pred_date == gt_date if pred_date is not None or gt_date is not None else True

    total_match = numeric_match(
        predicted.get("total_ttc"),
        _to_float(ground_truth.get("total")),  # update field name after exploring CORU
    )

    pred_count = len(predicted.get("line_items", []))
    gt_count = _to_int(ground_truth.get("line_item_count"))
    count_match = pred_count == gt_count if gt_count is not None else True

    return {
        "merchant_name": merchant_match,
        "date": date_match,
        "total_ttc": total_match,
        "line_item_count": count_match,
        "all_correct": all([merchant_match, date_match, total_match, count_match]),
    }


def _to_float(value: object) -> float | None:
    if value is None:
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _to_int(value: object) -> int | None:
    if value is None:
        return None
    try:
        return int(value)
    except (TypeError, ValueError):
        return None
```

**Note:** The field names `"total"` and `"line_item_count"` in `evaluate_receipt` are placeholders. Update them to match the actual CORU `ie` column names discovered during Task 2 dataset exploration.

- [ ] **Step 4: Run tests — expect all to pass**

```
pytest tests/test_metrics.py -v
```

Expected: all pass.

- [ ] **Step 5: Commit**

```
git add src/receipt_intelligence/eval/metrics.py tests/test_metrics.py
git commit -m "feat: evaluation metrics with Arabic Unicode normalization"
```

---

### Task 10: Evaluation runner — all three conditions

**Files:**
- Create: `src/receipt_intelligence/eval/runner.py`

- [ ] **Step 1: Create `src/receipt_intelligence/eval/runner.py`**

```python
"""Evaluation runner: three conditions (A, B, C) against CORU ie ground truth."""
from __future__ import annotations

import re
import time
from typing import Literal

import pandas as pd

from receipt_intelligence.clients.gemini import call_gemini
from receipt_intelligence.eval.dataset import iter_receipt_samples
from receipt_intelligence.eval.metrics import evaluate_receipt
from receipt_intelligence.pipeline import run_pipeline
from receipt_intelligence.stages.ocr import run_ocr

Condition = Literal["A", "B", "C"]


def _to_float(value: object) -> float | None:
    if value is None:
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None

_IMAGE_ONLY_PROMPT = """\
Extract structured data from this receipt image. Return ONLY a valid JSON object:
{
  "merchant_name": string or null,
  "date": string or null,
  "total_ttc": number or null,
  "total_ht": number or null,
  "tva_amount": number or null,
  "line_items": [{"description": string, "quantity": number, "unit_price": number, "amount": number}],
  "payment_method": string or null,
  "currency": string,
  "language_detected": "ar" or "fr" or "mixed",
  "extraction_confidence": "high" or "medium" or "low"
}
No markdown. No explanation. Raw JSON only.\
"""


def _run_condition_a(image_path: str) -> dict:
    """Gemini with image only — no OCR input."""
    import json
    raw = call_gemini(image_path, _IMAGE_ONLY_PROMPT)
    raw = raw.strip()
    raw = re.sub(r"^```(?:json)?\s*", "", raw)
    raw = re.sub(r"\s*```$", "", raw)
    try:
        return json.loads(raw)
    except Exception:
        return {"merchant_name": None, "date": None, "total_ttc": None, "line_items": []}


def _run_condition_b(image_path: str) -> dict:
    """PaddleOCR text only — regex-based extraction, no VLM."""
    blocks = run_ocr(image_path)
    full_text = "\n".join(b["text"] for b in blocks)

    total_ttc = None
    date = None
    merchant_name = None

    # Total TTC: look for number after TOTAL / مجموع
    total_match = re.search(
        r"(?:total\s*ttc|total|مجموع)[^\d]*(\d+[.,]\d{2})",
        full_text,
        re.IGNORECASE,
    )
    if total_match:
        total_ttc = float(total_match.group(1).replace(",", "."))

    # Date: common formats
    date_match = re.search(
        r"\b(\d{1,2}[/-]\d{1,2}[/-]\d{2,4})\b",
        full_text,
    )
    if date_match:
        date = date_match.group(1)

    # Merchant: first non-empty line heuristic
    lines = [b["text"].strip() for b in blocks if b["text"].strip()]
    if lines:
        merchant_name = lines[0]

    return {
        "merchant_name": merchant_name,
        "date": date,
        "total_ttc": total_ttc,
        "line_items": [],
        "extraction_confidence": "low",
    }


def _run_condition_c(image_path: str) -> dict:
    """Full pipeline: Gemini + PaddleOCR."""
    result = run_pipeline(image_path)
    data = dict(result["data"])
    # Smuggle validation flags into the dict so the runner can record them
    data["__validation_flags__"] = result.get("validation_flags", [])
    return data


def _detect_language(gt: dict) -> str:
    """Determine receipt language from ground truth. Update field name after Task 2."""
    lang_field = gt.get("language", gt.get("lang", ""))
    if "ar" in str(lang_field).lower():
        return "ar"
    if "fr" in str(lang_field).lower() or "en" in str(lang_field).lower():
        return "fr"
    return "mixed"


def run_evaluation(
    condition: Condition,
    n_samples: int = 100,
    output_dir: str = "data/results",
) -> pd.DataFrame:
    """Run one condition against n_samples from CORU. Writes results CSV.

    Returns a DataFrame with one row per receipt.
    """
    runners = {"A": _run_condition_a, "B": _run_condition_b, "C": _run_condition_c}
    runner = runners[condition]

    rows = []
    for i, (gt, img_path) in enumerate(iter_receipt_samples(n=n_samples)):
        start = time.perf_counter()
        try:
            predicted = runner(img_path)
            error = None
        except Exception as exc:
            predicted = {}
            error = str(exc)
        latency = time.perf_counter() - start

        language = _detect_language(gt)
        metrics = evaluate_receipt(predicted, gt, language=language)

        # Determine if GT has an arithmetic error (for validation catch rate metric)
        gt_ttc = _to_float(gt.get("total"))
        gt_ht = _to_float(gt.get("total_ht"))
        gt_tva = _to_float(gt.get("tva_amount"))
        gt_has_arithmetic_error = False
        if gt_ttc is not None and gt_ht is not None and gt_tva is not None:
            expected = gt_ht + gt_tva
            gt_has_arithmetic_error = abs(gt_ttc - expected) / max(abs(gt_ttc), 1e-6) > 0.05

        # Capture validation flags (only meaningful for condition C)
        validation_flags = predicted.get("__validation_flags__", [])
        flag_triggered = len(validation_flags) > 0

        rows.append({
            "sample_idx": i,
            "condition": condition,
            "language": language,
            "latency_s": round(latency, 3),
            "error": error,
            "gt_has_arithmetic_error": gt_has_arithmetic_error,
            "validation_flag_triggered": flag_triggered,
            **{f"match_{k}": v for k, v in metrics.items()},
        })

    df = pd.DataFrame(rows)

    import os
    os.makedirs(output_dir, exist_ok=True)
    out_path = f"{output_dir}/results_condition_{condition.lower()}.csv"
    df.to_csv(out_path, index=False)
    print(f"Saved {len(df)} rows to {out_path}")
    return df


def compare_conditions(results_dir: str = "data/results") -> pd.DataFrame:
    """Load all three CSVs and print a summary comparison table."""
    dfs = []
    for cond in ["a", "b", "c"]:
        path = f"{results_dir}/results_condition_{cond}.csv"
        try:
            df = pd.read_csv(path)
            dfs.append(df)
        except FileNotFoundError:
            print(f"Missing: {path}")

    if not dfs:
        raise FileNotFoundError("No results CSVs found. Run run_evaluation() first.")

    combined = pd.concat(dfs, ignore_index=True)

    # Validation catch rate: among receipts with GT arithmetic errors, % where Stage 3 flagged
    catch_rates = {}
    for cond, df in combined.groupby("condition"):
        gt_errors = df[df["gt_has_arithmetic_error"] == True]
        if len(gt_errors) > 0:
            catch_rates[cond] = gt_errors["validation_flag_triggered"].mean()
        else:
            catch_rates[cond] = float("nan")

    summary = (
        combined.groupby("condition")
        .agg(
            n_samples=("sample_idx", "count"),
            merchant_match=("match_merchant_name", "mean"),
            date_match=("match_date", "mean"),
            total_match=("match_total_ttc", "mean"),
            count_match=("match_line_item_count", "mean"),
            end_to_end=("match_all_correct", "mean"),
            avg_latency=("latency_s", "mean"),
            error_rate=("error", lambda x: x.notna().mean()),
        )
        .round(3)
    )
    summary["validation_catch_rate"] = pd.Series(catch_rates).round(3)
    print(summary.to_string())
    return summary
```

- [ ] **Step 2: Run a small evaluation (5 samples) to verify it works end-to-end**

```python
from receipt_intelligence.eval.runner import run_evaluation, compare_conditions

# Test each condition on 5 samples
run_evaluation("A", n_samples=5)
run_evaluation("B", n_samples=5)
run_evaluation("C", n_samples=5)
compare_conditions()
```

Expected: Three CSVs written to `data/results/`. Summary table printed.

- [ ] **Step 3: Run full evaluation (100 samples each)**

```python
run_evaluation("A", n_samples=100)
run_evaluation("B", n_samples=100)
run_evaluation("C", n_samples=100)
compare_conditions()
```

Share the results table with the user.

- [ ] **Step 4: Commit**

```
git add src/receipt_intelligence/eval/runner.py src/receipt_intelligence/eval/metrics.py
git commit -m "feat: evaluation runner, three conditions, comparison table"
```

---

## ⏸ PHASE 7: FastAPI + Streamlit

> **USER APPROVAL REQUIRED** before proceeding past this phase.

---

### Task 11: FastAPI server

**Files:**
- Create: `src/receipt_intelligence/api/routes.py`

- [ ] **Step 1: Create `src/receipt_intelligence/api/routes.py`**

```python
"""FastAPI server exposing the extraction pipeline."""
from __future__ import annotations

import tempfile
import os
from contextlib import asynccontextmanager

from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.responses import JSONResponse

from receipt_intelligence.pipeline import build_pipeline


@asynccontextmanager
async def lifespan(app: FastAPI):
    app.state.pipeline = build_pipeline()
    yield


app = FastAPI(title="Receipt Intelligence API", lifespan=lifespan)


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.post("/extract")
def extract_receipt(file: UploadFile = File(...)) -> JSONResponse:
    if file.content_type not in ("image/jpeg", "image/png"):
        raise HTTPException(status_code=415, detail="Only JPEG and PNG are supported.")

    suffix = ".jpg" if file.content_type == "image/jpeg" else ".png"
    with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as tmp:
        tmp.write(file.file.read())
        tmp_path = tmp.name

    try:
        result = app.state.pipeline.invoke({"image_path": tmp_path})
        return JSONResponse(content={
            "validated": result["validated"],
            "ocr_blocks": result.get("ocr_blocks", []),
        })
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))
    finally:
        os.unlink(tmp_path)
```

- [ ] **Step 2: Start the server and test `/health`**

```
uvicorn receipt_intelligence.api.routes:app --reload --port 8000
```

In a second terminal:
```
curl http://localhost:8000/health
```

Expected: `{"status":"ok"}`

- [ ] **Step 3: Test `/extract` with a sample receipt**

```
curl -X POST http://localhost:8000/extract \
  -F "file=@data/samples/your_receipt.jpg"
```

Expected: JSON response with `data`, `validation_flags`, `validation_passed`.

- [ ] **Step 4: Commit**

```
git add src/receipt_intelligence/api/routes.py
git commit -m "feat: FastAPI server with /extract and /health"
```

---

### Task 12: Streamlit dashboard

**Files:**
- Create: `src/receipt_intelligence/dashboard/app.py`

- [ ] **Step 1: Create `src/receipt_intelligence/dashboard/app.py`**

```python
"""Streamlit dashboard: Evaluation Results tab + Live Demo tab."""
from __future__ import annotations

import io
import json
import os

import httpx
import pandas as pd
import PIL.Image
import PIL.ImageDraw
import streamlit as st

st.set_page_config(page_title="Receipt Intelligence", layout="wide")

API_URL = os.getenv("API_URL", "http://localhost:8000")
RESULTS_DIR = "data/results"

tab_eval, tab_demo = st.tabs(["Evaluation Results", "Live Demo"])

# ── Tab 1: Evaluation Results ──────────────────────────────────────────────
with tab_eval:
    st.header("Evaluation Results — CORU Dataset")

    csvs = {
        cond: os.path.join(RESULTS_DIR, f"results_condition_{cond}.csv")
        for cond in ["a", "b", "c"]
    }
    available = {k: v for k, v in csvs.items() if os.path.exists(v)}

    if not available:
        st.warning(
            "No results CSVs found in `data/results/`. "
            "Run `run_evaluation()` from `eval/runner.py` first."
        )
    else:
        dfs = {k: pd.read_csv(v) for k, v in available.items()}
        combined = pd.concat(dfs.values(), ignore_index=True)

        summary = (
            combined.groupby("condition")
            .agg(
                Samples=("sample_idx", "count"),
                Merchant=("match_merchant_name", "mean"),
                Date=("match_date", "mean"),
                Total=("match_total_ttc", "mean"),
                LineItems=("match_line_item_count", "mean"),
                EndToEnd=("match_all_correct", "mean"),
                AvgLatency=("latency_s", "mean"),
            )
            .round(3)
        )
        st.subheader("Summary (all languages)")
        st.dataframe(summary, use_container_width=True)

        st.subheader("By language")
        lang_summary = (
            combined.groupby(["condition", "language"])["match_all_correct"]
            .mean()
            .round(3)
            .unstack("language")
        )
        st.dataframe(lang_summary, use_container_width=True)

        st.subheader("Per-receipt detail")
        selected_cond = st.selectbox("Condition", list(available.keys()))
        st.dataframe(dfs[selected_cond], use_container_width=True)

# ── Tab 2: Live Demo ───────────────────────────────────────────────────────
with tab_demo:
    st.header("Live Demo — Upload a Receipt")

    # Check API health
    try:
        r = httpx.get(f"{API_URL}/health", timeout=3)
        api_ok = r.status_code == 200
    except Exception:
        api_ok = False

    if not api_ok:
        st.error(
            f"API server not reachable at {API_URL}. "
            "Start it with: `uvicorn receipt_intelligence.api.routes:app --port 8000`"
        )
    else:
        st.success("API server online.")

    uploaded = st.file_uploader("Upload a receipt image (JPEG or PNG)", type=["jpg", "jpeg", "png"])

    if uploaded is not None and api_ok:
        col_img, col_json = st.columns([1, 1])

        with col_img:
            img = PIL.Image.open(uploaded)
            st.image(img, caption="Uploaded receipt", use_column_width=True)

        with st.spinner("Extracting…"):
            uploaded.seek(0)
            response = httpx.post(
                f"{API_URL}/extract",
                files={"file": (uploaded.name, uploaded.read(), uploaded.type)},
                timeout=60,
            )

        if response.status_code == 200:
            payload = response.json()
            validated = payload.get("validated", {})
            ocr_blocks = payload.get("ocr_blocks", [])
            data = validated.get("data", {})
            flags = validated.get("validation_flags", [])
            passed = validated.get("validation_passed", False)

            # Draw OCR bounding boxes on the image
            with col_img:
                draw_img = img.copy().convert("RGB")
                draw = PIL.ImageDraw.Draw(draw_img)
                for block in ocr_blocks:
                    x1, y1, x2, y2 = block["bbox"]
                    color = "#FF4B4B" if block["language"] == "ar" else "#4B9FFF"
                    draw.rectangle([x1, y1, x2, y2], outline=color, width=2)
                st.image(draw_img, caption="OCR blocks (red=Arabic, blue=French/Other)", use_column_width=True)

            with col_json:
                st.subheader("Extracted Data")
                st.json(data)

                if passed:
                    st.success("Validation passed")
                else:
                    st.error("Validation issues found")
                    for flag in flags:
                        st.warning(flag)
        else:
            st.error(f"API error {response.status_code}: {response.text}")
```

- [ ] **Step 2: Run the dashboard**

In a second terminal (API must be running in the first):
```
streamlit run src/receipt_intelligence/dashboard/app.py
```

Expected: browser opens at `http://localhost:8501`. Evaluation tab shows "No results CSVs found" (normal before running the evaluation). Live demo tab shows API status.

- [ ] **Step 3: Test the live demo end-to-end**

1. Ensure the API server is running in Terminal 1
2. In the Streamlit browser, upload `data/samples/your_receipt.jpg`
3. Verify JSON result appears on the right, validation indicator shows

- [ ] **Step 4: After evaluation CSVs exist, reload Streamlit and verify the Evaluation tab**

Expected: summary table, language breakdown, per-receipt detail all render correctly.

- [ ] **Step 5: Commit**

```
git add src/receipt_intelligence/dashboard/app.py
git commit -m "feat: Streamlit dashboard — evaluation results + live demo tabs"
```

---

## Appendix: Running Order Summary

```
# Phase 0
conda env create -f environment.yml && conda activate receipt-intelligence
pip install -e .

# Phase 1
python scripts/explore_coru.py    ← share output with user before continuing

# Phase 2
pytest tests/test_ocr.py -v

# Phase 3 — need GOOGLE_API_KEY in .env before this phase
pytest tests/test_extractor.py -v

# Phase 4
pytest tests/test_validator.py -v

# Phase 5
# Integration test in REPL (see Task 8 Step 2)

# Phase 6
pytest tests/test_metrics.py -v
# Then run full evaluation:
python -c "from receipt_intelligence.eval.runner import *; run_evaluation('A', 100); run_evaluation('B', 100); run_evaluation('C', 100); compare_conditions()"

# Phase 7
uvicorn receipt_intelligence.api.routes:app --reload --port 8000  # terminal 1
streamlit run src/receipt_intelligence/dashboard/app.py            # terminal 2
```
