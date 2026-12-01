# ChromaDB in RAG EVAL 2.0

## What is ChromaDB used for?

ChromaDB is the project's **local vector database**. During document ingestion, extracted text is split into chunks and converted into numerical **embeddings** using `all-MiniLM-L6-v2`. ChromaDB stores the embeddings alongside chunk text and source metadata.

When a user asks a question, ChromaDB embeds the question with the same model and finds chunks with similar vectors. Those chunks can then be used as evidence for the AI-generated answer.

**MySQL and ChromaDB have different jobs:** MySQL stores structured document, conversation, and evaluation records; ChromaDB supports semantic similarity search. MySQL's `document_chunks.chroma_id` links a chunk to its ChromaDB record.

## Where is it stored?

By default, the database is saved locally in `rag/chroma/`, using the collection `metrostate_documents`. These can be changed with `CHROMA_PATH` and `CHROMA_COLLECTION` in `.env`.

ChromaDB runs through the Python client; **you do not need to start a separate ChromaDB server** for this project's local setup. Ingest documents first so the collection has records.

## Inspect the database

Use the read-only developer utility [`scripts/inspect_chroma.py`](../scripts/inspect_chroma.py). From the **repository root**, activate your Python environment and run:

```bash
# Display five stored chunks and their metadata
python scripts/inspect_chroma.py --limit 5

# Show embedding dimensions and the first 10 vector values
python scripts/inspect_chroma.py --limit 3 --show-embeddings

# Display a complete vector
python scripts/inspect_chroma.py --limit 1 --full-embeddings

# Search ChromaDB for similar chunks
python scripts/inspect_chroma.py --query "Fall 2026 registration" --limit 3
```

Each record can include a **Chroma ID**, the **chunk's text**, **source metadata**, and a **384-number embedding**. Search results also report a **distance**, where a smaller value indicates a closer match under the collection's distance metric.

> **Note:** The `--query` command runs a direct ChromaDB vector search. The application's `rag/query.py` may produce a different ranking because it adds lexical reranking. The inspection script does not add, update, or delete collection records, although the ChromaDB client may maintain internal storage files.

## Related code

- [`rag/vector_store.py`](../rag/vector_store.py) — opens ChromaDB and indexes chunks.
- [`rag/query.py`](../rag/query.py) — retrieves and reranks matching chunks.
- [`rag/settings.py`](../rag/settings.py) — reads ChromaDB configuration.

Keep local ChromaDB data (`rag/chroma/`) and credentials (`.env`) out of Git; commit the inspection script and this README instead.
