"""Stage 2 — Retrieval (Embedding).

Searches the country-scoped chunks first; if nothing scores above
config.RELEVANCE_THRESHOLD, falls back to the global manual. If "global" is
selected, only global chunks are searched (no fallback branch).
"""

import json

import numpy as np

import config

_model = None
_chunks = None
_embeddings = None


def _load_model():
    global _model
    if _model is None:
        from sentence_transformers import SentenceTransformer

        _model = SentenceTransformer(config.EMBEDDING_MODEL)
    return _model


def _load_index():
    global _chunks, _embeddings
    if _chunks is None or _embeddings is None:
        if not config.CHUNKS_PATH.exists() or not config.EMBEDDINGS_PATH.exists():
            raise FileNotFoundError(
                "No document index found. Run `python ingest.py` "
                "(or click 'Re-index documents' in the app) first."
            )
        _chunks = json.loads(config.CHUNKS_PATH.read_text(encoding="utf-8"))
        _embeddings = np.load(config.EMBEDDINGS_PATH)
    return _chunks, _embeddings


def reset_cache():
    """Called after re-ingestion so the app picks up the fresh index."""
    global _chunks, _embeddings
    _chunks = None
    _embeddings = None


def _top_k_for_country(question_embedding, country, k):
    chunks, embeddings = _load_index()
    indices = [i for i, c in enumerate(chunks) if c["country"] == country]
    if not indices:
        return []
    sub_embeddings = embeddings[indices]
    # Some macOS BLAS backends emit a spurious "divide by zero" RuntimeWarning
    # on float32 matmul even though the inputs and outputs are all finite;
    # suppress it rather than let it alarm anyone watching the terminal.
    with np.errstate(all="ignore"):
        scores = sub_embeddings @ question_embedding
    order = np.argsort(-scores)[:k]
    return [(chunks[indices[i]], float(scores[i])) for i in order]


def search(question, country_selected):
    """country_selected: one of 'global', 'kenya', 'mozambique', 'india'.

    Returns {'chunks': [...], 'scores': [...], 'fell_back_to_global': bool}.
    """
    model = _load_model()
    question_embedding = np.asarray(
        model.encode(question, normalize_embeddings=True), dtype=np.float32
    )

    fell_back_to_global = False

    if country_selected == "global":
        results = _top_k_for_country(question_embedding, "global", config.TOP_K)
    else:
        results = _top_k_for_country(question_embedding, country_selected, config.TOP_K)
        best_score = results[0][1] if results else -1.0
        if not results or best_score < config.RELEVANCE_THRESHOLD:
            fell_back_to_global = True
            results = _top_k_for_country(question_embedding, "global", config.TOP_K)

    return {
        "chunks": [r[0] for r in results],
        "scores": [r[1] for r in results],
        "fell_back_to_global": fell_back_to_global,
    }
