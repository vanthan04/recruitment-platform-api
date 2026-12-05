"""Best-effort plain-text extraction, for CV analysis only — never used to
reconstruct or render the document. Legacy binary ``.doc`` is deliberately
unsupported rather than half-implemented, and a scanned/image-only PDF (no
extractable text) fails too: OCR is out of scope."""

from __future__ import annotations

import asyncio
import io

MIN_USABLE_TEXT_LENGTH = 20


class CvTextExtractor:
    async def extract_text(self, data: bytes, file_type: str) -> str:
        if file_type == "PDF":
            text = await asyncio.to_thread(_extract_from_pdf, data)
        elif file_type == "DOCX":
            text = await asyncio.to_thread(_extract_from_docx, data)
        elif file_type == "DOC":
            raise ValueError(
                "Legacy .doc files are not supported for CV analysis — re-upload as PDF or DOCX"
            )
        else:
            raise ValueError(f"Unsupported CV file type for analysis: {file_type}")

        if len(text.strip()) < MIN_USABLE_TEXT_LENGTH:
            raise ValueError(
                "No extractable text found in CV file (possibly a scanned/image-only document)"
            )
        return text


def _extract_from_pdf(data: bytes) -> str:
    from pypdf import PdfReader

    reader = PdfReader(io.BytesIO(data))
    return "\n".join(page.extract_text() or "" for page in reader.pages)


def _extract_from_docx(data: bytes) -> str:
    import mammoth

    return str(mammoth.extract_raw_text(io.BytesIO(data)).value)
