# Lexi Classification Engine

> **Intelligent PDF classification and structured data extraction powered by Claude AI.**

## Architecture

```
Client
  │
  ▼
FastAPI  (api.py)
  │
  ├─→ PDFExtractor       (src/extractor.py)
  │       ├─ PyMuPDF  — raw text + metadata
  │       └─ pdfplumber — layout-aware text
  │
  ├─→ SchemaExtractor    (src/schema_extractor.py)
  │       ├─ First pass  — full document extraction
  │       └─ Refinement  — re-extracts low-confidence (<0.75) fields
  │
  └─→ Pydantic validator → JSON response
```

## Quick Start

### 1. Install dependencies

```bash
pip install -r requirements.txt
```

### 2. Configure environment

```bash
cp .env.example .env
# Edit .env and set ANTHROPIC_API_KEY and API_SECRET_KEY
```

### 3. Run locally

```bash
uvicorn api:app --reload --port 8000
```

### 4. Run with Docker

```bash
docker compose up --build
```

---

## API Reference

### `POST /api/v1/classify`

**Auth:** `X-Api-Key: <your API_SECRET_KEY>` header

**Content-Type:** `multipart/form-data`

| Field           | Type   | Required | Description                                      |
|-----------------|--------|----------|--------------------------------------------------|
| `pdf_file`      | File   | ✅        | PDF document to analyse (max 10 MB)              |
| `schema`        | String | ✅        | JSON object mapping field names to descriptions  |
| `document_type` | String | ❌        | Hint for extraction (e.g. `"Commercial Invoice"`) |

**Example request (curl):**

```bash
curl -X POST http://localhost:8000/api/v1/classify \
  -H "X-Api-Key: your-secret-api-key-here" \
  -F "pdf_file=@invoice.pdf" \
  -F 'schema={"invoice_number":"Invoice number","total_amount":"Total amount in EUR"}' \
  -F "document_type=Export Commercial Invoice"
```

**Example response:**

```json
{
  "document_type": "Export Commercial Invoice",
  "extraction_timestamp": "2026-03-02T06:00:00Z",
  "fields": {
    "invoice_number": {
      "value": "INV-2024-001",
      "confidence": 0.97,
      "page": 1
    },
    "total_amount": {
      "value": "€12,500.00",
      "confidence": 0.95,
      "page": 2
    }
  },
  "overall_confidence": 0.96,
  "warnings": []
}
```

---

## Environment Variables

| Variable            | Default                      | Description                         |
|---------------------|------------------------------|-------------------------------------|
| `ANTHROPIC_API_KEY` | —                            | **Required.** Your Anthropic key.   |
| `API_SECRET_KEY`    | —                            | API auth key. Leave blank to disable auth (dev). |
| `DEFAULT_MODEL`     | `claude-sonnet-4-20250514`   | Claude model to use.                |
| `MAX_PDF_SIZE_MB`   | `10`                         | Maximum allowed PDF file size.      |

---

## Project Structure

```
lexi-classification/
├── api.py                  # FastAPI app + endpoint
├── requirements.txt        # Python dependencies
├── Dockerfile
├── docker-compose.yml
├── .env.example
└── src/
    ├── __init__.py
    ├── extractor.py        # Two-pass PDF text extraction
    ├── schema_extractor.py # Claude-based field extraction + refinement
    └── pipeline.py         # Orchestration layer
```

---

## Accuracy Best Practices

1. **Two-pass extraction** — PyMuPDF for speed, pdfplumber for layout accuracy
2. **Confidence thresholding** — fields with confidence < 0.75 trigger a refinement pass
3. **Pydantic validation** — all Claude output is validated and coerced
4. **Text truncation guard** — documents > 80k chars are safely truncated with a warning
5. **Low-confidence warnings** — fields still below threshold after refinement are flagged

## Health Check

```bash
curl http://localhost:8000/health
# {"status":"ok","pipeline_ready":true}
```
