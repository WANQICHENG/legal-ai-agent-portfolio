"""Create or refresh the isolated legal_laws index from the local registry."""

from __future__ import annotations

import argparse
import os
from pathlib import Path

from app.rag.embeddings import get_embedding_model
from legal_knowledge.indexer import index_articles
from legal_knowledge.loader import load_articles, load_registry
from legal_knowledge.models import LegalArticle
from legal_knowledge.registry import REGISTRY_PATH, resolve_dataset_path
from legal_knowledge.vector_store import (
    DEFAULT_LEGAL_PERSIST_PATH,
    LegalVectorStore,
)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Build the offline legal_laws Chroma collection.",
    )
    parser.add_argument("--registry", type=Path, default=REGISTRY_PATH)
    parser.add_argument(
        "--persist-path",
        type=Path,
        default=Path(
            os.environ.get("LEGAL_VECTOR_DB_PATH", DEFAULT_LEGAL_PERSIST_PATH)
        ),
    )
    return parser.parse_args()


def load_registered_articles(registry_path: Path) -> tuple[LegalArticle, ...]:
    registry = load_registry(registry_path)
    articles: list[LegalArticle] = []
    for source in registry["sources"]:
        for relative_path in source["articles"]:
            articles.extend(load_articles(resolve_dataset_path(relative_path)))
    return tuple(articles)


def main() -> int:
    args = parse_args()
    articles = load_registered_articles(args.registry)
    store = LegalVectorStore(
        args.persist_path,
        embeddings=get_embedding_model(),
    )
    indexed = index_articles(articles, store)
    print(
        f"Legal index ready: collection={store.collection_name} "
        f"indexed={indexed} total={store.count}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
