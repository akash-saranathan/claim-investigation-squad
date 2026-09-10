"""Long-term / semantic memory (AC-06, AC-07): a Chroma collection persisted
to disk with Sentence-Transformers embeddings.

Opening a store against the same `db_path` from a brand-new process
reconnects to the same persisted collection — this is what makes
cross-session recall (AC-07) possible, as opposed to `short_term.py`'s
in-process-only store.
"""

import os
import time
import uuid

# Force the embedding model to load from the local cache only, with no
# network probe at all. Chroma's own SentenceTransformerEmbeddingFunction
# does not pass local_files_only through to the underlying model, so even
# with these env vars set it can still stall on an unauthenticated Hugging
# Face Hub request under rate-limiting. Loading the model directly (below)
# and passing it to Chroma as a plain callable avoids that path entirely.
os.environ.setdefault("HF_HUB_OFFLINE", "1")
os.environ.setdefault("TRANSFORMERS_OFFLINE", "1")

import chromadb
from chromadb.api.types import EmbeddingFunction
from sentence_transformers import SentenceTransformer

DEFAULT_DB_PATH = "chroma_db"
COLLECTION_NAME = "claim_investigation_memory"
EMBEDDING_MODEL_NAME = "all-MiniLM-L6-v2"


class _LocalEmbeddingFunction(EmbeddingFunction):
    """Chroma embedding function backed by a locally-cached SentenceTransformer.

    Loaded once per process with `local_files_only=True` — never attempts a
    network call, unlike Chroma's built-in SentenceTransformerEmbeddingFunction.
    Subclasses `EmbeddingFunction` (rather than just duck-typing `__call__`)
    to inherit its concrete `embed_query` default, which Chroma's query path
    calls directly.
    """

    def __init__(self, model_name: str = EMBEDDING_MODEL_NAME):
        self._model = SentenceTransformer(model_name, local_files_only=True)

    def __call__(self, input: list[str]) -> list[list[float]]:
        return self._model.encode(list(input)).tolist()

    def name(self) -> str:
        return f"local-sentence-transformer:{EMBEDDING_MODEL_NAME}"


def open_store(db_path: str = DEFAULT_DB_PATH):
    """Opens (creating if needed) the persistent semantic memory collection
    at `db_path`. A fresh call with the same `db_path` — including from a
    new process — reconnects to the same on-disk data."""
    client = chromadb.PersistentClient(path=db_path)
    return client.get_or_create_collection(COLLECTION_NAME, embedding_function=_LocalEmbeddingFunction())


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
