"""Text splitting rules shared by document ingestion."""

from langchain_core.documents import Document
from langchain_text_splitters import RecursiveCharacterTextSplitter


DEFAULT_CHUNK_SIZE = 800
DEFAULT_CHUNK_OVERLAP = 120


class DocumentSplitter:
    def __init__(
        self,
        chunk_size: int = DEFAULT_CHUNK_SIZE,
        chunk_overlap: int = DEFAULT_CHUNK_OVERLAP,
    ) -> None:
        self._splitter = RecursiveCharacterTextSplitter(
            chunk_size=chunk_size,
            chunk_overlap=chunk_overlap,
            separators=["\n\n", "\n", "。", "；", "，", " ", ""],
            length_function=len,
        )

    def split(self, documents: list[Document]) -> list[Document]:
        """Split documents while retaining source metadata and global chunk order."""
        chunks = self._splitter.split_documents(documents)
        usable_chunks: list[Document] = []
        for chunk in chunks:
            if not chunk.page_content.strip():
                continue
            chunk.metadata = {
                **chunk.metadata,
                "chunk_index": len(usable_chunks),
            }
            usable_chunks.append(chunk)
        return usable_chunks
