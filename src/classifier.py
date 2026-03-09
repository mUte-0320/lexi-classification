"""
src/classifier.py

Auto-classify document text into one of the supported predefined schemas.
"""

from __future__ import annotations

import logging
from typing import Optional

import openai

from .document_schemas import SUPPORTED_TYPES

logger = logging.getLogger(__name__)

SYSTEM_PROMPT = """\
You are an expert document classifier. 
Your job is to read the first few pages of a document and classify it into exactly one of the supported categories below.

CATEGORIES:
{categories}

Rules:
1. Respond with the exact string of the category name — nothing else.
2. If the document is ANY type of invoice, bill, or commercial invoice, return "Commercial Invoice".
3. If the document clearly fits one of the other categories, return that name.
4. If it is ambiguous, unknown, or fits none of them well, return "Generic".
"""


class DocumentClassifier:
    """Classifies document text into a predefined category using OpenAI."""

    # We only need the first ~2-3 pages to identify what a document is
    MAX_TEXT_CHARS = 8000

    def __init__(self, api_key: str, model: str = "gpt-4o-mini") -> None:
        self._client = openai.OpenAI(api_key=api_key)
        self._model = model
        self._categories_str = "\n".join(f"- {c}" for c in SUPPORTED_TYPES)

    def classify(self, document_text: str) -> str:
        """
        Classifies the text and returns the matching document type string.
        Falls back to "Generic" on failure or unrecognized output.
        """
        truncated_text = document_text[: self.MAX_TEXT_CHARS]
        system = SYSTEM_PROMPT.format(categories=self._categories_str)

        try:
            logger.debug("Calling OpenAI classifier model=%s", self._model)
            response = self._client.chat.completions.create(
                model=self._model,
                messages=[
                    {"role": "system", "content": system},
                    {"role": "user", "content": f"Document text:\n{truncated_text}"},
                ],
                max_tokens=64,
                temperature=0,  # Strict classification
            )
            result = (response.choices[0].message.content or "Generic").strip()

            # Ensure the model returned a valid category
            if result in SUPPORTED_TYPES:
                logger.info("Classified document as: '%s'", result)
                return result
            else:
                logger.warning(
                    "Classifier returned unrecognized category '%s', falling back to 'Generic'", result
                )
                return "Generic"

        except Exception as exc:
            logger.error("Auto-classification failed (%s), falling back to 'Generic'", exc)
            return "Generic"
