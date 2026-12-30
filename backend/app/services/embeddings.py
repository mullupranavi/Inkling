"""Text embeddings for similarity search.

Providers (EMBEDDING_PROVIDER):
- "fastembed" (default): free local semantic model BAAI/bge-small-en-v1.5 (384-d, ONNX, CPU).
  Downloads ~130 MB from Hugging Face on first use, then works offline. Catches paraphrases
  ("Small LLMs on laptops" ≈ "Small language models run on a laptop").
- "openai": any OpenAI-compatible /embeddings endpoint.
- "hash": dependency-free feature-hashing embedder. Only catches near-identical headlines;
  used automatically if the configured provider can't load.

Each vector is stored with the name of the model that made it, and dedup only compares
vectors from the same model, so switching providers never mixes incompatible spaces.
"""
import hashlib
import logging
import math
import re
from functools import lru_cache

import httpx

from app.core.config import get_settings

log = logging.getLogger(__name__)

HASH_MODEL = "hash-v1"
_WORD = re.compile(r"[a-z0-9]+(?:[.+#][a-z0-9]+)*")
_STOP = {
    "a", "an", "the", "and", "or", "of", "to", "in", "on", "for", "with", "is", "are", "was",
    "be", "by", "at", "as", "it", "its", "this", "that", "from", "how", "why", "what", "new",
    "you", "your", "we", "our", "i", "my", "show", "hn", "ask",
}


# --- hash embedder --------------------------------------------------------------------

def _features(text: str) -> list[str]:
    words = [w for w in _WORD.findall(text.lower()) if w not in _STOP]
    feats = [f"w:{w}" for w in words]
    feats += [f"b:{a}_{b}" for a, b in zip(words, words[1:])]
    for w in words:
        padded = f"#{w}#"
        feats += [f"c:{padded[i:i + 3]}" for i in range(len(padded) - 2)]
    return feats


def hash_embed(text: str, dim: int) -> list[float]:
    vec = [0.0] * dim
    for feat in _features(text):
        h = int.from_bytes(hashlib.blake2b(feat.encode(), digest_size=8).digest(), "little")
        idx, sign = h % dim, 1.0 if (h >> 63) & 1 else -1.0
        weight = 1.0 if feat[0] == "c" else (2.0 if feat[0] == "w" else 1.5)
        vec[idx] += sign * weight
    norm = math.sqrt(sum(v * v for v in vec)) or 1.0
    return [v / norm for v in vec]


# --- fastembed / API ------------------------------------------------------------------

@lru_cache(maxsize=1)
def _fastembed_model():
    from fastembed import TextEmbedding  # lazy: heavy import

    return TextEmbedding("BAAI/bge-small-en-v1.5")


def _api_embed(texts: list[str]) -> list[list[float]]:
    s = get_settings()
    resp = httpx.post(
        f"{s.embedding_base_url.rstrip('/')}/embeddings",
        headers={"Authorization": f"Bearer {s.embedding_api_key}"},
        json={"model": s.embedding_model, "input": texts, "dimensions": s.embedding_dim},
        timeout=60,
    )
    resp.raise_for_status()
    return [d["embedding"] for d in sorted(resp.json()["data"], key=lambda d: d["index"])]


def embed_texts(texts: list[str]) -> tuple[str, list[list[float]]]:
    """Embed a batch. Returns (model_name, vectors); falls back to the hash embedder on error."""
    s = get_settings()
    if not texts:
        return HASH_MODEL, []
    try:
        if s.embedding_provider == "fastembed":
            return "bge-small-en-v1.5", [[float(x) for x in v] for v in _fastembed_model().embed(texts)]
        if s.embedding_provider == "openai" and s.embedding_api_key:
            out: list[list[float]] = []
            for i in range(0, len(texts), 64):
                out += _api_embed(texts[i:i + 64])
            return s.embedding_model, out
    except Exception as exc:  # noqa: BLE001 - never let embeddings stop the pipeline
        log.warning("Embedding provider '%s' failed (%s); using hash embedder", s.embedding_provider, exc)
    return HASH_MODEL, [hash_embed(t, s.embedding_dim) for t in texts]


def threshold_for(model: str) -> float:
    """Semantic models use DEDUP_THRESHOLD (0.85); hash vectors score lower for the same story."""
    s = get_settings()
    return s.dedup_threshold_hash if model == HASH_MODEL else s.dedup_threshold


def cosine(a: list[float], b: list[float]) -> float:
    dot = sum(x * y for x, y in zip(a, b))
    na = math.sqrt(sum(x * x for x in a))
    nb = math.sqrt(sum(y * y for y in b))
    return dot / (na * nb) if na and nb else 0.0
