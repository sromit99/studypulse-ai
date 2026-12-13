"""
File text extraction utilities for TXT, MD, PDF, and DOCX uploads.
"""

from __future__ import annotations

import io
import os
import zipfile
import xml.etree.ElementTree as ET
from pypdf import PdfReader

ALLOWED_EXTENSIONS = {".txt", ".md", ".pdf", ".docx"}
MAX_UPLOAD_BYTES = 5 * 1024 * 1024  # 5 MB


class FileParseError(ValueError):
    """Raised when an uploaded file cannot be parsed or fails validation."""


def extract_text_from_bytes(filename: str, content: bytes) -> str:
    """Validate extension/size and extract UTF-8 text from TXT, MD, PDF, or DOCX."""
    if not filename:
        raise FileParseError("Filename is required")
    if len(content) == 0:
        raise FileParseError("Uploaded file is empty")
    if len(content) > MAX_UPLOAD_BYTES:
        raise FileParseError("File exceeds maximum allowed size of 5 MB")

    ext = os.path.splitext(filename)[1].lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise FileParseError(
            f"Unsupported file type '{ext}'. Allowed: {', '.join(sorted(ALLOWED_EXTENSIONS))}"
        )

    if ext in {".txt", ".md"}:
        try:
            text = content.decode("utf-8")
        except UnicodeDecodeError:
            text = content.decode("latin-1", errors="replace")
        return text.strip()

    if ext == ".pdf":
        try:
            reader = PdfReader(io.BytesIO(content))
            pages = [(page.extract_text() or "").strip() for page in reader.pages]
            text = "\n".join(p for p in pages if p)
        except Exception as exc:
            raise FileParseError(f"Failed to parse PDF: {exc}") from exc
        if not text:
            raise FileParseError("No extractable text found in PDF")
        return text

    # .docx (ZIP archive with word/document.xml)
    try:
        with zipfile.ZipFile(io.BytesIO(content)) as zf:
            if "word/document.xml" not in zf.namelist():
                raise FileParseError("Invalid DOCX archive: missing word/document.xml")
            xml_bytes = zf.read("word/document.xml")
        root = ET.fromstring(xml_bytes)
        paragraphs = []
        for para in root.iter():
            if para.tag.endswith("}p"):
                texts = [node.text for node in para.iter() if node.tag.endswith("}t") and node.text]
                if texts:
                    paragraphs.append("".join(texts))
        text = "\n".join(paragraphs).strip()
    except FileParseError:
        raise
    except Exception as exc:
        raise FileParseError(f"Failed to parse DOCX: {exc}") from exc

    if not text:
        raise FileParseError("No extractable text found in DOCX")
    return text
