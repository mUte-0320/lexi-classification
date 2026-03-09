"""
src/extractor.py

PDF text extraction using PyMuPDF (fitz) and pdfplumber.
Provides per-page text with layout context for downstream Claude prompting.
"""

from __future__ import annotations

import io
import logging
from dataclasses import dataclass, field
from typing import Optional

import fitz  # PyMuPDF
import pdfplumber

logger = logging.getLogger(__name__)


@dataclass
class PageContent:
    """Holds extracted content for a single PDF page."""

    page_number: int  # 1-indexed
    raw_text: str
    layout_text: str  # pdfplumber layout-aware text
    width: float
    height: float
    metadata: dict = field(default_factory=dict)


@dataclass
class DocumentContent:
    """Holds the full extracted content from a PDF document."""

    pages: list[PageContent]
    total_pages: int
    file_name: str
    pdf_metadata: dict = field(default_factory=dict)

    @property
    def full_text(self) -> str:
        """Concatenated text from all pages with page markers."""
        parts = []
        for page in self.pages:
            parts.append(f"--- PAGE {page.page_number} ---\n{page.layout_text or page.raw_text}")
        return "\n\n".join(parts)

    def page_text(self, page_number: int) -> Optional[str]:
        """Get text for a specific page (1-indexed). Returns None if not found."""
        for page in self.pages:
            if page.page_number == page_number:
                return page.layout_text or page.raw_text
        return None


class PDFExtractor:
    """
    Two-pass PDF extractor:
      1. PyMuPDF — fast raw text, metadata, and page geometry
      2. pdfplumber — layout-preserving text for table-heavy documents
    """

    def __init__(self, max_size_mb: float = 10.0) -> None:
        self.max_size_bytes = int(max_size_mb * 1024 * 1024)

    def extract(self, pdf_bytes: bytes, file_name: str = "document.pdf") -> DocumentContent:
        """
        Extract text from a PDF byte stream.

        Args:
            pdf_bytes: Raw PDF file bytes.
            file_name: Original file name (used for logging/metadata).

        Returns:
            DocumentContent with per-page extracted content.

        Raises:
            ValueError: If file exceeds size limit or cannot be parsed.
        """
        if len(pdf_bytes) > self.max_size_bytes:
            raise ValueError(
                f"PDF size {len(pdf_bytes) / 1024 / 1024:.1f} MB exceeds "
                f"limit of {self.max_size_bytes / 1024 / 1024:.0f} MB"
            )

        logger.info("Extracting PDF: %s (%d bytes)", file_name, len(pdf_bytes))

        # Pass 1 — PyMuPDF raw text + metadata
        fitz_pages, pdf_metadata = self._extract_with_fitz(pdf_bytes)

        # Pass 2 — pdfplumber layout-aware text
        plumber_pages = self._extract_with_plumber(pdf_bytes)

        # Merge results
        pages: list[PageContent] = []
        for i, fitz_page in enumerate(fitz_pages):
            plumber_text = plumber_pages.get(i + 1, "")
            
            # If pdfplumber found text, only use it if it's not significantly less than what fitz/OCR found
            stripped_plumber = plumber_text.strip()
            fitz_text = fitz_page["text"]
            
            use_plumber = bool(stripped_plumber) and len(stripped_plumber) >= len(fitz_text) * 0.5
            
            pages.append(
                PageContent(
                    page_number=i + 1,
                    raw_text=fitz_text,
                    layout_text=plumber_text if use_plumber else fitz_text,
                    width=fitz_page["width"],
                    height=fitz_page["height"],
                )
            )

        doc = DocumentContent(
            pages=pages,
            total_pages=len(pages),
            file_name=file_name,
            pdf_metadata=pdf_metadata,
        )
        logger.info("Extracted %d pages from %s", doc.total_pages, file_name)
        return doc

    # ------------------------------------------------------------------
    # Private helpers
    # ------------------------------------------------------------------

    def _extract_with_fitz(self, pdf_bytes: bytes) -> tuple[list[dict], dict]:
        """Extract raw text and metadata using PyMuPDF. Tries OCR if text is empty."""
        import pytesseract
        from PIL import Image

        # Ensure tesseract command is in PATH, or specify Windows default install path
        pytesseract.pytesseract.tesseract_cmd = r'C:\Program Files\Tesseract-OCR\tesseract.exe'

        pages = []
        metadata = {}
        try:
            with fitz.open(stream=pdf_bytes, filetype="pdf") as doc:
                metadata = dict(doc.metadata or {})
                for page in doc:
                    text = page.get_text("text").strip()  # plain text
                    
                    # --- OCR Fallback for Scanned Pages ---
                    if not text or len(text) < 20: 
                        logger.info(f"Page {page.number + 1} appears to be a scan. Running OCR...")
                        import re

                        # Render at 6x zoom — high DPI gives Tesseract the best chance with blurry scans
                        pix = page.get_pixmap(matrix=fitz.Matrix(6, 6))
                        img = Image.frombytes("RGB", [pix.width, pix.height], pix.samples)
                        
                        # Convert to grayscale only — do NOT apply filters as they destroy thin letter strokes
                        img = img.convert('L')
                        
                        # Run Tesseract with LSTM engine in auto-segmentation mode
                        # --oem 1 = LSTM-only engine (more accurate than legacy), --psm 3 = fully auto layout
                        ocr_text = pytesseract.image_to_string(img, config='--oem 1 --psm 3 -c preserve_interword_spaces=1')
                        
                        # --- OCR Post-Processing & Typo Correction ---
                        text = ocr_text.strip()
                        # Fix common OCR number/letter mix-ups inside UPPERCASE words only
                        # e.g., 'C0MPANY' -> 'COMPANY', 'L1NE' -> 'LINE'
                        text = re.sub(r'\b([A-Z][A-Z]*)0([A-Z]+)\b', r'\1O\2', text)
                        text = re.sub(r'\b([A-Z][A-Z]*)1([A-Z]+)\b', r'\1I\2', text)
                        # ---------------------------------------------
                        # ---------------------------------------------
                        
                        if text:
                            logger.info(f"OCR extracted {len(text)} chars from page {page.number + 1}.")
                        else:
                            logger.warning(f"OCR failed to find text on page {page.number + 1}.")
                    # --------------------------------------

                    rect = page.rect
                    pages.append(
                        {
                            "text": text,
                            "width": rect.width,
                            "height": rect.height,
                        }
                    )
        except Exception as exc:
            logger.error("PyMuPDF extraction failed: %s", exc)
            raise ValueError(f"Failed to parse PDF with PyMuPDF: {exc}") from exc
        return pages, metadata

    def _extract_with_plumber(self, pdf_bytes: bytes) -> dict[int, str]:
        """Extract layout-aware text using pdfplumber. Returns {page_num: text}."""
        result: dict[int, str] = {}
        try:
            with pdfplumber.open(io.BytesIO(pdf_bytes)) as pdf:
                for i, page in enumerate(pdf.pages, start=1):
                    text = page.extract_text(x_tolerance=3, y_tolerance=3) or ""
                    result[i] = text
        except Exception as exc:
            logger.warning("pdfplumber extraction failed (using fitz fallback): %s", exc)
        return result
