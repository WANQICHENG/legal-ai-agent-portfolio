from __future__ import annotations

from pathlib import Path
import sys
from typing import Any

import chromadb
from langchain_core.embeddings import Embeddings
import pytest


AI_SERVICE_ROOT = Path(__file__).resolve().parents[2]
if str(AI_SERVICE_ROOT) not in sys.path:
    sys.path.insert(0, str(AI_SERVICE_ROOT))

from legal_knowledge.loader import load_articles
from legal_knowledge.vector_store import LegalVectorStore


class KeywordEmbeddings(Embeddings):
    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return [self._vector(text) for text in texts]

    def embed_query(self, text: str) -> list[float]:
        return self._vector(text)

    @staticmethod
    def _vector(text: str) -> list[float]:
        return [
            float(text.count("履行")),
            float(text.count("解除")),
            float(text.count("违约")),
            0.1,
        ]


@pytest.fixture
def chroma_client() -> Any:
    return chromadb.EphemeralClient()


@pytest.fixture
def legal_store(tmp_path: Path, chroma_client: Any) -> LegalVectorStore:
    return LegalVectorStore(
        tmp_path / "legal-chroma",
        embeddings=KeywordEmbeddings(),
        client=chroma_client,
    )


@pytest.fixture
def sample_articles():
    return load_articles()
