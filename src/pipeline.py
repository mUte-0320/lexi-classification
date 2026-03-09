"""
src/pipeline.py

Orchestrates the full classification pipeline:
  1. PDF extraction (PDFExtractor)
  2. Schema-based field extraction (SchemaExtractor)
  3. Returns a validated ExtractionResult

Configuration is loaded from environment variables / .env file.
"""

from __future__ import annotations

import logging
import os

from dotenv import load_dotenv

from .classifier import DocumentClassifier
from .document_schemas import DOCUMENT_SCHEMAS
from .extractor import PDFExtractor
from .schema_extractor import ExtractionResult, SchemaExtractor

load_dotenv()

logger = logging.getLogger(__name__)


class ClassificationPipeline:
    """
    End-to-end pipeline: PDF bytes → Auto-classify → ExtractionResult.

    Usage:
        pipeline = ClassificationPipeline()
        result = pipeline.run_auto(pdf_bytes)
    """

    def __init__(self) -> None:
        api_key = os.getenv("OPENAI_API_KEY", "")
        if not api_key:
            logger.warning(
                "OPENAI_API_KEY is not set — classify requests will fail until it is provided."
            )
        model = os.getenv("DEFAULT_MODEL", "gpt-4o-mini")
        max_pdf_mb = float(os.getenv("MAX_PDF_SIZE_MB", "10"))

        self._extractor = PDFExtractor(max_size_mb=max_pdf_mb)
        self._classifier = DocumentClassifier(api_key=api_key, model=model)
        self._schema_extractor = SchemaExtractor(api_key=api_key, model=model)

        logger.info("ClassificationPipeline initialised (model=%s, max_pdf=%.0f MB)", model, max_pdf_mb)

    def run_auto(
        self,
        pdf_bytes: bytes,
        file_name: str = "document.pdf",
    ) -> ExtractionResult:
        """
        Run the full auto-classification and extraction pipeline.

        Args:
            pdf_bytes: Raw PDF content.
            file_name: Original filename for logging.

        Returns:
            Validated ExtractionResult.
        """
        logger.info("Pipeline start — auto-classification for file=%s", file_name)

        # Step 1 — Extract text from PDF
        doc_content = self._extractor.extract(pdf_bytes, file_name=file_name)
        logger.info("PDF extracted: %d pages", doc_content.total_pages)

        # Step 2 — Auto-classify document type
        doc_type = self._classifier.classify(doc_content.full_text)
        
        # Step 3 — Get corresponding predefined schema
        schema = DOCUMENT_SCHEMAS.get(doc_type, DOCUMENT_SCHEMAS["Generic"])
        logger.info("Active schema for '%s': %d fields", doc_type, len(schema))

        # Step 4 — OpenAI-based field extraction with optional refinement
        result = self._schema_extractor.extract(
            document_text=doc_content.full_text,
            schema=schema,
            document_type=doc_type,
        )

        logger.info(
            "Pipeline complete — overall_confidence=%.2f warnings=%d",
            result.overall_confidence,
            len(result.warnings),
        )
        return result
