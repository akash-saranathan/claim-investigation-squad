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


class LocalEmbeddingFunction(EmbeddingFunction):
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


_embedding_function_cache: LocalEmbeddingFunction | None = None


def _get_embedding_function() -> LocalEmbeddingFunction:
    """Loads the SentenceTransformer model once per process and reuses it —
    each fresh instantiation costs several seconds re-loading weights from
    disk, which would otherwise make every graph run (any node that writes
    to memory) noticeably slower for no benefit. The embedding function
    itself doesn't depend on which `db_path`/collection it's attached to,
    so sharing one instance across different `open_store()` calls is safe."""
    global _embedding_function_cache
    if _embedding_function_cache is None:
        _embedding_function_cache = LocalEmbeddingFunction()
    return _embedding_function_cache


def open_store(db_path: str | None = None):
    """Opens (creating if needed) the persistent semantic memory collection
    at `db_path`. A fresh call with the same `db_path` — including from a
    new process — reconnects to the same on-disk data.

    `db_path` defaults to the module-level `DEFAULT_DB_PATH`, looked up at
    call time (not baked in as a parameter default) so tests can
    monkeypatch `DEFAULT_DB_PATH` to redirect callers that don't pass an
    explicit path — e.g. the graph nodes in `src/graph/workers/referral.py`,
    which call `open_store()` with no arguments and can't accept one (a
    LangGraph node's signature is fixed to `(state) -> dict`)."""
    if db_path is None:
        db_path = DEFAULT_DB_PATH
    client = chromadb.PersistentClient(path=db_path)
    return client.get_or_create_collection(COLLECTION_NAME, embedding_function=_get_embedding_function())


def write_fact(
    collection,
    session_id: str,
    fact_text: str,
    importance: float = 0.5,
    written_at: float | None = None,
    fact_id: str | None = None,
) -> str:
    """Writes a fact. If `fact_id` is omitted, a random id is generated (a
    fresh, never-colliding entry every call). If `fact_id` is given, an
    existing entry with that id is *updated* (upsert) rather than
    duplicated — used by callers that want "latest outcome for X" semantics,
    e.g. one memory entry per claim, updated if the claim is re-investigated."""
    written_at = time.time() if written_at is None else written_at
    metadata = {"session_id": session_id, "importance": importance, "written_at": written_at}

    if fact_id is None:
        fact_id = str(uuid.uuid4())
        collection.add(ids=[fact_id], documents=[fact_text], metadatas=[metadata])
    else:
        collection.upsert(ids=[fact_id], documents=[fact_text], metadatas=[metadata])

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
