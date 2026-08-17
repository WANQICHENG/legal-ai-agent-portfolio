"""Load supported files into LangChain documents."""

from __future__ import annotations

from io import BytesIO
from pathlib import Path

from langchain_core.documents import Document
from pypdf import PdfReader


class DocumentLoadError(ValueError):
    """Raised when an uploaded document cannot be read safely."""


SUPPORTED_EXTENSIONS = {".txt", ".pdf"}


def load_document(filename: str, content: bytes) -> list[Document]:
    """Read a TXT or PDF upload and preserve source/page metadata."""
    safe_filename = Path(filename or "").name
    extension = Path(safe_filename).suffix.lower()

    if extension not in SUPPORTED_EXTENSIONS:
        raise DocumentLoadError("Only .txt and .pdf files are supported")
    if not content:
        raise DocumentLoadError("Uploaded file is empty")

    if extension == ".txt":
        return _load_txt(safe_filename, content)
    return _load_pdf(safe_filename, content)


def _load_txt(filename: str, content: bytes) -> list[Document]:
    try:
        text = content.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise DocumentLoadError("TXT files must use UTF-8 encoding") from exc

    if not text.strip():
        raise DocumentLoadError("Document contains no readable text")

    return [
        Document(
            page_content=text,
            metadata={
                "source": filename,
                "filename": filename,
                "file_type": "txt",
                "page": None,
            },
        )
    ]


def _load_pdf(filename: str, content: bytes) -> list[Document]:
    try:
        reader = PdfReader(BytesIO(content))
        documents = [
            Document(
                page_content=text,
                metadata={
                    "source": filename,
                    "filename": filename,
                    "file_type": "pdf",
                    "page": page_number,
                },
            )
            for page_number, page in enumerate(reader.pages, start=1)
            if (text := (page.extract_text() or "").strip())
        ]
    except Exception as exc:
        raise DocumentLoadError("Unable to read the PDF file") from exc

    if not documents:
        raise DocumentLoadError("PDF contains no extractable text")
    return documents
