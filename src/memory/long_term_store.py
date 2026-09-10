"""Long-term / semantic memory (AC-06, AC-07): a Chroma collection persisted
to disk with Sentence-Transformers embeddings.

Opening a store against the same `db_path` from a brand-new process
reconnects to the same persisted collection — this is what makes
cross-session recall (AC-07) possible, as opposed to `short_term.py`'s
in-process-only store.
"""

import time
import uuid

import chromadb
from chromadb.utils import embedding_functions

DEFAULT_DB_PATH = "chroma_db"
COLLECTION_NAME = "claim_investigation_memory"
EMBEDDING_MODEL_NAME = "all-MiniLM-L6-v2"


def open_store(db_path: str = DEFAULT_DB_PATH):
    """Opens (creating if needed) the persistent semantic memory collection
    at `db_path`. A fresh call with the same `db_path` — including from a
    new process — reconnects to the same on-disk data."""
    client = chromadb.PersistentClient(path=db_path)
    embedding_fn = embedding_functions.SentenceTransformerEmbeddingFunction(
        model_name=EMBEDDING_MODEL_NAME
    )
    return client.get_or_create_collection(COLLECTION_NAME, embedding_function=embedding_fn)


def write_fact(
    collection,
    session_id: str,
    fact_text: str,
    importance: float = 0.5,
    written_at: float | None = None,
) -> str:
    fact_id = str(uuid.uuid4())
    written_at = time.time() if written_at is None else written_at
    collection.add(
        ids=[fact_id],
        documents=[fact_text],
        metadatas=[
            {"session_id": session_id, "importance": importance, "written_at": written_at}
        ],
    )
    return fact_id


def recall(collection, query_text: str, top_k: int = 3) -> list[dict]:
    """Semantic search over stored facts, most similar first."""
    result = collection.query(query_texts=[query_text], n_results=top_k)
    facts = []
    for id_, doc, meta, distance in zip(
        result["ids"][0], result["documents"][0], result["metadatas"][0], result["distances"][0]
    ):
        facts.append({"id": id_, "text": doc, "metadata": meta, "distance": distance})
    return facts
