# Fintech Document Extractor

Turns photos of Moroccan receipts and invoices into validated, structured JSON using OCR and Claude.
Built for use cases like cashback and loyalty apps (proof of purchase), expense management and credit file checks.

## How it works

```
image ──► OCR (Tesseract) ──► Claude (structured outputs, JSON schema) ──► Pydantic model ──► business rules ──► routing
```

1. **OCR**: the image is preprocessed (grayscale, contrast, upscaling) and read with Tesseract (French and English). A mean confidence score is kept.
2. **Extraction**: Claude receives the OCR text (mode `ocr`), or the image and the OCR text (mode `vision`). Structured outputs constrain the response to the `FinancialDocument` JSON schema.
3. **Parsing**: the SDK parses the JSON into the Pydantic model. If parsing fails, the request is retried once.
4. **Business rules** (`validate.py`): line items add up to the subtotal, HT + TVA = TTC, TVA rate is a Moroccan rate (0, 7, 10, 14, 20%), TVA amount matches the rate, 15 digit ICE, no future date, required fields present.
5. **Routing**: a document with no issues is `auto_approved`. Otherwise it is `needs_review` for a human. Low OCR confidence also forces a review in `ocr` mode.

The LLM only extracts what is printed. It never fixes totals itself, so arithmetic errors on the document are caught by the rules instead of being hidden.

## Project structure

```
docextract/
  schema.py      data model (FinancialDocument, ExtractionResult)
  ocr.py         preprocessing + Tesseract
  extractor.py   Claude call with structured outputs, retry on parse error
  validate.py    business rules
  pipeline.py    end to end orchestration
  api.py         FastAPI endpoint
  cli.py         single file command line
scripts/
  generate_samples.py   synthetic receipts and invoices with ground truth labels
  evaluate.py           field level accuracy, routing accuracy, latency and tokens
tests/                  run without an API key (fake Claude client)
```

## Setup (Windows PowerShell)

1. Install Tesseract with French: https://github.com/UB-Mannheim/tesseract/wiki (tick "French" during install), then add `C:\Program Files\Tesseract-OCR` to your PATH.
2. In the project folder:

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
notepad .env   # paste your Anthropic API key
```

## Run

```powershell
python -m pytest -q                                   # tests, no API key needed
python -m scripts.generate_samples --n 12             # rebuild sample documents
python -m docextract.cli data/samples/doc_01.png --mode vision
python -m scripts.evaluate --mode ocr                 # accuracy with OCR text only
python -m scripts.evaluate --mode vision              # accuracy with image + OCR text
uvicorn docextract.api:app --reload                   # API docs at http://127.0.0.1:8000/docs
```

## Docker

```powershell
docker build -t doc-extractor .
docker run -p 8000:8000 --env-file .env doc-extractor
```

## Results

12 labeled synthetic documents (6 clean, 6 degraded), Claude Sonnet 5.5.

| Mode | Field accuracy | Routing accuracy | Avg latency | Tokens in / out | Cost (12 docs) |
|------|----------------|------------------|-------------|-----------------|----------------|
| ocr | 66.7% | 58.3% | 3.8 s | 22,289 / 3,835 | about $0.08 |
| vision | 100% | 100% | 3.3 s | 30,157 / 3,486 | about $0.10 |

Findings:
- OCR text alone fails on degraded photos: Tesseract confidence drops below 60 and dates and totals are lost. Those documents were all routed to human review, so none were auto-approved with missing fields.
- Sending the image as well as the OCR text fixes this: every field is extracted correctly, and the document with a wrong printed total is the only one sent to review.
- Vision mode uses about 35% more input tokens and costs under 1 cent per document, with similar latency.

### Iteration: payment method
The first vision run scored 97.5%, with payment method at 75%. The model read the receipts correctly but translated French labels ("Especes") into English because of the schema hint "e.g. cash, card, wallet". Payment method is now a fixed category (`cash`, `card`, `wallet`, `other`), which is also more useful for analytics. Result after the fix: 100%, with no regression on other fields.

## Data

All sample documents are synthetic and fictional. Half are degraded (blur, rotation, noise) to mimic phone photos. The last one has a deliberately wrong printed total, which the pipeline should route to `needs_review`.
