"""Embedding model adapter used by the vector store."""

from __future__ import annotations

from functools import lru_cache

from chromadb.utils.embedding_functions import DefaultEmbeddingFunction
from langchain_core.embeddings import Embeddings

from app.core.config import get_settings


class ChromaOnnxEmbedding(Embeddings):
    """Chroma's local ONNX MiniLM model behind LangChain's Embeddings API."""

    def __init__(self, model_name: str) -> None:
        self.model_name = model_name
        self._embedding_function = DefaultEmbeddingFunction()

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        if not texts:
            return []
        return [vector.tolist() for vector in self._embedding_function(texts)]

    def embed_query(self, text: str) -> list[float]:
        return self._embedding_function([text])[0].tolist()


@lru_cache
def get_embedding_model() -> Embeddings:
    return ChromaOnnxEmbedding(get_settings().embedding_model)

