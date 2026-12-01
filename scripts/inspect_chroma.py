
#!/usr/bin/env python3
"""Inspect RAG EVAL 2.0 ChromaDB records without changing indexed documents.

Examples (run from the repository root)::

    python scripts/inspect_chroma.py --limit 5
    python scripts/inspect_chroma.py --limit 3 --show-embeddings
    python scripts/inspect_chroma.py --query "When does Fall 2026 registration begin?"
    python scripts/inspect_chroma.py --query "registration" --limit 3 --full-embeddings

Uses the same .env-based CHROMA_PATH, CHROMA_COLLECTION and EMBEDDING_MODEL
settings as the RAG application. It never creates a collection or modifies
records. Chroma's PersistentClient may maintain its own storage internals.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Any

# The script lives at <project-root>/scripts/inspect_chroma.py.
PROJECT_ROOT = Path(__file__).resolve().parents[1]
RAG_DIR = PROJECT_ROOT / "rag"


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Inspect stored chunks, metadata, embeddings, or similarity-search results in ChromaDB."
    )
    parser.add_argument(
        "--limit", type=int, default=5, metavar="N",
        help="Maximum records or matches to display (default: 5).",
    )
    parser.add_argument(
        "--query", type=str, metavar="TEXT",
        help="Run a direct Chroma vector similarity search instead of listing records.",
    )
    embeddings = parser.add_mutually_exclusive_group()
    embeddings.add_argument(
        "--show-embeddings", action="store_true",
        help="Show embedding dimension and first 10 vector values.",
    )
    embeddings.add_argument(
        "--full-embeddings", action="store_true",
        help="Show the entire stored vector (can be verbose).",
    )
    parser.add_argument(
        "--text-chars", type=int, default=500, metavar="N",
        help="Maximum characters of each chunk to display (default: 500; 0 = all).",
    )
    args = parser.parse_args(argv)

    if args.limit <= 0:
        parser.error("--limit must be greater than zero")
    if args.text_chars < 0:
        parser.error("--text-chars cannot be negative")
    if args.query is not None and not args.query.strip():
        parser.error("--query cannot be empty")

    return args


def list_values(values: Any, count: int) -> list[Any]:
    """Normalize lists/NumPy arrays/None from Chroma without truth tests."""
    if values is None:
        return [None] * count
    return list(values)


def display_records(
    result: dict[str, Any],
    *,
    show_vectors: bool,
    full_vectors: bool,
    text_chars: int,
    is_query: bool,
) -> None:
    # Chroma get(): flat arrays; query(): arrays grouped per input query.
    if is_query:
        ids = result.get("ids", [[]])[0]
        documents = result.get("documents", [[]])
        metadatas = result.get("metadatas", [[]])
        distances = result.get("distances", [[]])
        embeddings = result.get("embeddings")

        documents = documents[0] if documents else None
        metadatas = metadatas[0] if metadatas else None
        distances = distances[0] if distances else None
        embeddings = (
            embeddings[0]
            if embeddings is not None and len(embeddings)
            else None
        )
    else:
        ids = result.get("ids", [])
        documents = result.get("documents")
        metadatas = result.get("metadatas")
        distances = None
        embeddings = result.get("embeddings")

    ids = list(ids)
    documents = list_values(documents, len(ids))
    metadatas = list_values(metadatas, len(ids))
    distances = list_values(distances, len(ids))
    embeddings = list_values(embeddings, len(ids))

    if not ids:
        print("No matching records found.")
        return

    for i, chroma_id in enumerate(ids):
        print(f"\n{'MATCH' if is_query else 'RECORD'} {i + 1}")
        print(f"  ID: {chroma_id}")

        if distances[i] is not None:
            print(
                f"  Distance: {float(distances[i]):.6f} "
                "(smaller means nearer)"
            )

        content = documents[i] or ""
        if text_chars and len(content) > text_chars:
            content = content[:text_chars] + "… [truncated]"

        print(f"  Text: {content}")
        print("  Metadata:")

        meta = metadatas[i]
        if isinstance(meta, dict):
            for key, value in sorted(meta.items()):
                print(f"    {key}: {value}")
        else:
            print(f"    {meta}")

        if show_vectors or full_vectors:
            vector = embeddings[i]
            if vector is None:
                print("  Embedding: not returned")
            else:
                print(f"  Embedding dimensions: {len(vector)}")
                output = vector if full_vectors else vector[:10]
                values = [
                    round(float(value), 6)
                    for value in output
                ]
                print(f"  Embedding values: {values}")

                if not full_vectors and len(vector) > 10:
                    print(
                        f"  … {len(vector) - 10} "
                        "additional values hidden"
                    )


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)

    if not RAG_DIR.is_dir():
        print(
            f"Error: missing project rag/ directory: {RAG_DIR}",
            file=sys.stderr,
        )
        print(
            "Save this file as scripts/inspect_chroma.py "
            "in the repository.",
            file=sys.stderr,
        )
        return 1

    sys.path.insert(0, str(RAG_DIR))

    try:
        import chromadb
        from chromadb.utils.embedding_functions import DefaultEmbeddingFunction
        from settings import load_settings
    except ImportError as exc:
        print(
            f"Error: required Python dependency is missing: {exc}",
            file=sys.stderr,
        )
        print(
            "Install dependencies from rag/requirements.txt "
            "using your project virtual environment.",
            file=sys.stderr,
        )
        return 1

    try:
        settings = load_settings()

        if settings.embedding_model != "all-MiniLM-L6-v2":
            raise ValueError(
                "The project vector store supports "
                "EMBEDDING_MODEL=all-MiniLM-L6-v2 only."
            )

        if not settings.chroma_path.is_dir():
            print(
                "ChromaDB storage directory does not exist: "
                f"{settings.chroma_path}",
                file=sys.stderr,
            )
            print(
                "Check CHROMA_PATH in .env, or ingest documents first.",
                file=sys.stderr,
            )
            return 1

        client = chromadb.PersistentClient(
            path=str(settings.chroma_path)
        )

        # Deliberately get_collection, NOT get_or_create_collection.
        collection = client.get_collection(
            name=settings.chroma_collection,
            embedding_function=DefaultEmbeddingFunction(),
        )

        count = collection.count()

        print(f"Storage path: {settings.chroma_path}")
        print(f"Collection: {collection.name}")
        print(f"Embedding model: {settings.embedding_model}")
        print(f"Indexed chunks: {count}")

        if count == 0:
            print("The collection exists but contains no records.")
            return 0

        limit = min(args.limit, count)
        show_vectors = args.show_embeddings or args.full_embeddings

        include = ["documents", "metadatas"]

        if show_vectors:
            include.append("embeddings")

        if args.query is None:
            result = collection.get(
                limit=limit,
                include=include,
            )
            is_query = False
        else:
            print(f"Question: {args.query}")

            # Direct Chroma query; does NOT do lexical reranking.
            result = collection.query(
                query_texts=[args.query],
                n_results=limit,
                include=include + ["distances"],
            )
            is_query = True

        display_records(
            result,
            show_vectors=show_vectors,
            full_vectors=args.full_embeddings,
            text_chars=args.text_chars,
            is_query=is_query,
        )
        return 0

    except Exception as exc:
        print(
            f"Unable to inspect ChromaDB: {exc}",
            file=sys.stderr,
        )
        print(
            "Verify .env settings and the ChromaDB installation. "
            "No records were modified by this script.",
            file=sys.stderr,
        )
        return 1


if __name__ == "__main__":
    sys.exit(main())

