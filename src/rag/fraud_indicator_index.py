"""Agentic-RAG index over the fraud-typology corpus (AC-11).

Indexing and retrieval are local (Sentence-Transformers embeddings via
Chroma, same as `src/memory/long_term_store.py` — no Gemini call involved
here). What makes this "agentic" is that the *decision* to call this tool
lives with the model (`src/rag/rag_tool.py`), not this indexing module.
"""

import pathlib

import chromadb

from src.memory.long_term_store import LocalEmbeddingFunction

DEFAULT_DB_PATH = "chroma_rag_db"
COLLECTION_NAME = "fraud_typology_corpus"
CORPUS_DIR = pathlib.Path("data/fraud_typology_corpus")


def build_index(db_path: str = DEFAULT_DB_PATH, corpus_dir: pathlib.Path = CORPUS_DIR):
    """Indexes every file in `corpus_dir` (idempotent — re-adding an
    existing id is a no-op in Chroma's `add`, so re-running is safe)."""
    client = chromadb.PersistentClient(path=db_path)
    collection = client.get_or_create_collection(
        COLLECTION_NAME, embedding_function=LocalEmbeddingFunction()
    )

    existing_ids = set(collection.get()["ids"])
    for doc_path in sorted(corpus_dir.glob("*.md")):
        doc_id = doc_path.stem
        if doc_id in existing_ids:
            continue
        collection.add(ids=[doc_id], documents=[doc_path.read_text(encoding="utf-8")])

    return collection


def search(query: str, top_k: int = 2, db_path: str = DEFAULT_DB_PATH) -> list[dict]:
    collection = build_index(db_path=db_path)
    result = collection.query(query_texts=[query], n_results=top_k)
    return [
        {"id": id_, "text": doc, "distance": distance}
        for id_, doc, distance in zip(
            result["ids"][0], result["documents"][0], result["distances"][0]
        )
    ]
