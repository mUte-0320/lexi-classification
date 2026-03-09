"""
api.py

FastAPI application exposing POST /api/v1/classify.

Auth: X-API-Key header (compared against API_SECRET_KEY env var).
"""

from __future__ import annotations

import json
import logging
import os
from contextlib import asynccontextmanager
from typing import Annotated, Optional

from dotenv import load_dotenv
from fastapi import Depends, FastAPI, File, Form, Header, HTTPException, UploadFile, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from src.pipeline import ClassificationPipeline

load_dotenv()

# ---------------------------------------------------------------------------
# Logging
# ---------------------------------------------------------------------------
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s — %(message)s",
)
logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------
MAX_PDF_SIZE_BYTES = int(os.getenv("MAX_PDF_SIZE_MB", "10")) * 1024 * 1024
API_SECRET_KEY = os.getenv("API_SECRET_KEY", "")

# ---------------------------------------------------------------------------
# Pipeline singleton (initialised once on startup)
# ---------------------------------------------------------------------------
_pipeline: Optional[ClassificationPipeline] = None


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Initialise the pipeline once on startup."""
    global _pipeline
    logger.info("⚙️  Initialising ClassificationPipeline…")
    try:
        _pipeline = ClassificationPipeline()
        logger.info("✅  Pipeline ready.")
    except Exception as exc:
        logger.warning("⚠️  Pipeline init failed (%s) — server will start but classify will return 503.", exc)
        _pipeline = None
    yield
    logger.info("🛑  Shutting down.")


# ---------------------------------------------------------------------------
# App
# ---------------------------------------------------------------------------
app = FastAPI(
    title="Lexi Classification Engine",
    description=(
        "Intelligent document classification and structured data extraction "
        "powered by Claude AI and PyMuPDF."
    ),
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ---------------------------------------------------------------------------
# Auth dependency
# ---------------------------------------------------------------------------
async def verify_api_key(x_api_key: Annotated[str, Header()] = "") -> None:
    """Validates the X-Api-Key header against API_SECRET_KEY env var."""
    if not API_SECRET_KEY:
        # If no key is configured, skip auth (development mode)
        logger.warning("API_SECRET_KEY not configured — auth is disabled.")
        return
    if x_api_key != API_SECRET_KEY:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or missing API key.",
            headers={"WWW-Authenticate": "ApiKey"},
        )


# ---------------------------------------------------------------------------
# Routes
# ---------------------------------------------------------------------------
from fastapi.responses import HTMLResponse

@app.get("/", tags=["UI"], include_in_schema=False)
async def index():
    """Simple HTML UI for uploading documents."""
    return HTMLResponse("""
    <!DOCTYPE html>
    <html lang="en">
    <head>
        <meta charset="UTF-8">
        <title>Lexi Classification Engine</title>
        <link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&display=swap" rel="stylesheet">
        <style>
            :root {
                --primary: #4F46E5;
                --primary-hover: #4338CA;
                --bg: #0F172A;
                --panel: #1E293B;
                --text: #F8FAFC;
                --text-muted: #94A3B8;
                --success: #10B981;
                --warning: #F59E0B;
                --error: #EF4444;
                --border: #334155;
            }
            body {
                font-family: 'Inter', sans-serif;
                background-color: var(--bg);
                color: var(--text);
                margin: 0;
                padding: 40px 20px;
                display: flex;
                flex-direction: column;
                align-items: center;
                min-height: 100vh;
                box-sizing: border-box;
            }
            h1 {
                font-weight: 700;
                margin-bottom: 8px;
                background: linear-gradient(to right, #818CF8, #C084FC);
                -webkit-background-clip: text;
                -webkit-text-fill-color: transparent;
            }
            p.subtitle {
                color: var(--text-muted);
                margin-bottom: 40px;
            }
            .container {
                width: 100%;
                max-width: 900px;
                display: flex;
                flex-direction: column;
                gap: 24px;
            }
            .drop-zone {
                border: 2px dashed var(--border);
                border-radius: 12px;
                padding: 60px 40px;
                text-align: center;
                background-color: rgba(30, 41, 59, 0.5);
                transition: all 0.3s ease;
                cursor: pointer;
                position: relative;
                overflow: hidden;
            }
            .drop-zone:hover, .drop-zone.dragover {
                border-color: var(--primary);
                background-color: rgba(79, 70, 229, 0.1);
            }
            .drop-zone input[type="file"] {
                position: absolute;
                inset: 0;
                opacity: 0;
                cursor: pointer;
                width: 100%;
            }
            .btn {
                background-color: var(--primary);
                color: white;
                border: none;
                padding: 12px 24px;
                border-radius: 8px;
                font-size: 16px;
                font-weight: 600;
                cursor: pointer;
                transition: background-color 0.2s;
                margin-top: 20px;
                position: relative;
                z-index: 10;
            }
            .btn:hover { background-color: var(--primary-hover); }
            .btn:disabled { background-color: var(--border); cursor: not-allowed; }
            
            /* Loader */
            .loader {
                display: none;
                flex-direction: column;
                align-items: center;
                gap: 16px;
                padding: 40px;
            }
            .spinner {
                width: 40px;
                height: 40px;
                border: 4px solid rgba(255, 255, 255, 0.1);
                border-left-color: var(--primary);
                border-radius: 50%;
                animation: spin 1s linear infinite;
            }
            @keyframes spin { to { transform: rotate(360deg); } }
            
            /* Results Panel */
            .results {
                display: none;
                background-color: var(--panel);
                border-radius: 12px;
                border: 1px solid var(--border);
                overflow: hidden;
                box-shadow: 0 10px 15px -3px rgba(0, 0, 0, 0.5);
                animation: fadeIn 0.5s ease;
            }
            @keyframes fadeIn { from { opacity: 0; transform: translateY(10px); } to { opacity: 1; transform: translateY(0); } }
            
            .results-header {
                padding: 20px;
                border-bottom: 1px solid var(--border);
                display: flex;
                justify-content: space-between;
                align-items: center;
            }
            .results-title { font-weight: 600; font-size: 1.1rem; }
            .confidence-badge {
                padding: 4px 10px;
                border-radius: 20px;
                font-size: 0.85rem;
                font-weight: 600;
            }
            .conf-high { background-color: rgba(16, 185, 129, 0.2); color: #34D399; }
            .conf-medium { background-color: rgba(245, 158, 11, 0.2); color: #FBBF24; }
            .conf-low { background-color: rgba(239, 68, 68, 0.2); color: #F87171; }
            
            .field-grid {
                display: grid;
                grid-template-columns: repeat(auto-fill, minmax(300px, 1fr));
                gap: 16px;
                padding: 20px;
            }
            .field-card {
                background: rgba(15, 23, 42, 0.6);
                border: 1px solid var(--border);
                border-radius: 8px;
                padding: 16px;
            }
            .field-name {
                font-size: 0.85rem;
                color: var(--text-muted);
                text-transform: uppercase;
                letter-spacing: 0.05em;
                margin-bottom: 8px;
            }
            .field-value {
                font-size: 1.05rem;
                font-weight: 500;
                word-break: break-word;
            }
            .field-meta {
                display: flex;
                justify-content: space-between;
                margin-top: 12px;
                font-size: 0.8rem;
                color: var(--text-muted);
            }
            .meta-val {
                display: inline-flex;
                align-items: center;
                gap: 4px;
            }
            
            .raw-json {
                padding: 20px;
                background: #0f172a;
                border-top: 1px solid var(--border);
                font-family: monospace;
                font-size: 0.9rem;
                color: #a78bfa;
                white-space: pre-wrap;
                overflow-x: auto;
            }
        </style>
    </head>
    <body>
        <h1>Lexi Classification</h1>
        <p class="subtitle">AI-powered document data extraction</p>
        
        <div class="container">
            <div class="drop-zone" id="dropZone">
                <input type="file" id="fileInput" accept=".pdf" />
                <div style="margin-bottom: 12px;">
                    <svg width="48" height="48" viewBox="0 0 24 24" fill="none" stroke="var(--primary)" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
                        <path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"></path>
                        <path d="M14 2v6h6"></path>
                        <path d="M12 18v-6"></path>
                        <path d="M9 15l3-3 3 3"></path>
                    </svg>
                </div>
                <h3 style="margin: 0 0 8px 0; font-weight: 600;">Click or drag PDF to upload</h3>
                <p style="margin: 0; color: var(--text-muted); font-size: 0.9rem;">Maximum file size 10MB</p>
                <div id="fileNameDisplay" style="margin-top: 16px; font-weight: 500; color: var(--primary);"></div>
                <button class="btn" id="uploadBtn" style="display: none;">Classify Document</button>
            </div>
            
            <div class="loader" id="loader">
                <div class="spinner"></div>
                <p>Analyzing document & extracting structured data...</p>
            </div>
            
            <div class="results" id="results">
                <div class="results-header">
                    <div class="results-title">
                        Document Type: <span id="docType" style="color: var(--primary);">Invoice</span>
                    </div>
                    <div class="confidence-badge" id="overallConf">Overall Confidence: 0%</div>
                </div>
                <div class="field-grid" id="fieldGrid">
                    <!-- Fields injected here -->
                </div>
                <div style="padding: 0 20px 20px;">
                    <button class="btn" onclick="document.getElementById('rawJson').style.display = document.getElementById('rawJson').style.display === 'none' ? 'block' : 'none'" style="background: transparent; border: 1px solid var(--border); margin-top: 0; width: 100%;">Toggle Raw JSON</button>
                </div>
                <div class="raw-json" id="rawJson" style="display: none;"></div>
            </div>
        </div>

        <script>
            const dropZone = document.getElementById('dropZone');
            const fileInput = document.getElementById('fileInput');
            const fileNameDisplay = document.getElementById('fileNameDisplay');
            const uploadBtn = document.getElementById('uploadBtn');
            const loader = document.getElementById('loader');
            const results = document.getElementById('results');
            
            let selectedFile = null;

            ['dragenter', 'dragover', 'dragleave', 'drop'].forEach(eventName => {
                dropZone.addEventListener(eventName, preventDefaults, false);
            });

            function preventDefaults(e) {
                e.preventDefault();
                e.stopPropagation();
            }

            ['dragenter', 'dragover'].forEach(eventName => {
                dropZone.addEventListener(eventName, () => dropZone.classList.add('dragover'), false);
            });

            ['dragleave', 'drop'].forEach(eventName => {
                dropZone.addEventListener(eventName, () => dropZone.classList.remove('dragover'), false);
            });

            dropZone.addEventListener('drop', (e) => {
                handleFiles(e.dataTransfer.files);
            });

            fileInput.addEventListener('change', function(e) {
                handleFiles(this.files);
            });

            function handleFiles(files) {
                if (files.length > 0 && files[0].type === 'application/pdf') {
                    selectedFile = files[0];
                    fileNameDisplay.textContent = `Selected: ${selectedFile.name}`;
                    uploadBtn.style.display = 'inline-block';
                    results.style.display = 'none';
                } else {
                    alert('Please select a valid PDF file.');
                }
            }

            uploadBtn.addEventListener('click', async (e) => {
                e.stopPropagation(); 
                if (!selectedFile) return;

                const formData = new FormData();
                formData.append('pdf_file', selectedFile);

                uploadBtn.style.display = 'none';
                loader.style.display = 'flex';
                results.style.display = 'none';

                try {
                    const response = await fetch('/api/v1/classify', {
                        method: 'POST',
                        body: formData
                    });

                    const data = await response.json();
                    
                    if (!response.ok) {
                        throw new Error(data.detail || 'Classification failed');
                    }

                    renderResults(data);
                } catch (error) {
                    alert(`Error: ${error.message}`);
                    uploadBtn.style.display = 'inline-block';
                } finally {
                    loader.style.display = 'none';
                }
            });

            function renderResults(data) {
                document.getElementById('docType').textContent = data.document_type;
                
                const confPercent = Math.round(data.overall_confidence * 100);
                const confBadge = document.getElementById('overallConf');
                confBadge.textContent = `Confidence: ${confPercent}%`;
                confBadge.className = 'confidence-badge ' + getConfClass(data.overall_confidence);
                
                const grid = document.getElementById('fieldGrid');
                grid.innerHTML = '';
                
                for (const [key, field] of Object.entries(data.fields || {})) {
                    // Safe guard against undefined or null fields
                    const safeField = field || { value: null, confidence: 0, page: '-' };
                    
                    let valStr = safeField.value;
                    if (valStr === null) valStr = '<span style="color: var(--text-muted)">Not found</span>';
                    else if (typeof valStr === 'object') valStr = '<pre style="margin:0;font-size:0.82rem;white-space:pre-wrap;color:#c4b5fd;max-height:200px;overflow-y:auto">' + JSON.stringify(valStr, null, 2) + '</pre>';
                    else valStr = String(valStr);
                    
                    const fieldHtml = `
                        <div class="field-card">
                            <div class="field-name">${key.replace(/_/g, ' ')}</div>
                            <div class="field-value">${valStr}</div>
                            <div class="field-meta">
                                <span class="meta-val" style="color: ${getConfColor(safeField.confidence || 0)}">
                                    <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" style="margin-right:2px"><path d="M22 11.08V12a10 10 0 1 1-5.93-9.14"></path><polyline points="22 4 12 14.01 9 11.01"></polyline></svg>
                                    ${Math.round((safeField.confidence || 0) * 100)}%
                                </span>
                                <span class="meta-val">
                                    <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" style="margin-right:2px"><path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"></path><polyline points="14 2 14 8 20 8"></polyline><line x1="16" y1="13" x2="8" y2="13"></line><line x1="16" y1="17" x2="8" y2="17"></line><polyline points="10 9 9 9 8 9"></polyline></svg>
                                    Pg ${safeField.page || '-'}
                                </span>
                            </div>
                        </div>
                    `;
                    grid.insertAdjacentHTML('beforeend', fieldHtml);
                }
                
                document.getElementById('rawJson').textContent = JSON.stringify(data, null, 2);
                results.style.display = 'block';
            }
            
            function getConfClass(conf) {
                if (conf >= 0.9) return 'conf-high';
                if (conf >= 0.7) return 'conf-medium';
                return 'conf-low';
            }
            
            function getConfColor(conf) {
                if (conf >= 0.9) return '#34D399';
                if (conf >= 0.7) return '#FBBF24';
                return '#F87171';
            }
        </script>
    </body>
    </html>
    """)

@app.get("/health", tags=["Health"])
async def health():
    """Simple health check."""
    return {"status": "ok", "pipeline_ready": _pipeline is not None}


@app.post(
    "/api/v1/classify",
    tags=["Classification"],
    summary="Auto-classify and extract fields from a PDF document",
    dependencies=[Depends(verify_api_key)],
)
async def classify(
    pdf_file: Annotated[UploadFile, File(description="PDF document to analyse")],
) -> JSONResponse:
    """
    **Auto-classify and extract structured data from a PDF.**

    - `pdf_file` — multipart PDF upload (max 10 MB by default)

    The engine will auto-detect the document type (e.g. Invoice, Contract) 
    and automatically extract the relevant fields.
    """
    # ── Validate file type ──────────────────────────────────────────────
    if pdf_file.content_type not in ("application/pdf", "application/octet-stream"):
        raise HTTPException(
            status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            detail=f"Unsupported file type '{pdf_file.content_type}'. Only PDF files are accepted.",
        )

    # ── Read & size-check ───────────────────────────────────────────────
    pdf_bytes = await pdf_file.read()
    if len(pdf_bytes) > MAX_PDF_SIZE_BYTES:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail=f"File size {len(pdf_bytes) / 1024 / 1024:.1f} MB exceeds the {MAX_PDF_SIZE_BYTES // 1024 // 1024} MB limit.",
        )
    if not pdf_bytes:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Uploaded PDF is empty.")

    # ── Run pipeline ────────────────────────────────────────────────────
    if _pipeline is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Pipeline not yet initialised. Please retry in a moment.",
        )

    try:
        result = _pipeline.run_auto(
            pdf_bytes=pdf_bytes,
            file_name=pdf_file.filename or "document.pdf",
        )
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))
    except Exception as exc:
        logger.exception("Unexpected pipeline error")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Internal extraction error: {exc}",
        )

    return JSONResponse(content=result.model_dump())
