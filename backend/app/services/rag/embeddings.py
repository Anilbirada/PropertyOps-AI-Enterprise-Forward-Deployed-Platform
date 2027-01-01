import hashlib
import math
import re
from typing import Dict, List, Sequence

from ...core.config import get_settings

settings = get_settings()

# Process-local cache keyed by (model, content_hash) to avoid duplicate embedding generation
_EMBEDDING_CACHE: Dict[tuple[str, str], List[float]] = {}


def _l2_normalize(vec: List[float]) -> List[float]:
    norm = math.sqrt(sum(v * v for v in vec))
    if norm <= 1e-12:
        return vec
    return [round(v / norm, 6) for v in vec]


def _local_dense_embed(text: str, dims: int) -> List[float]:
    """
    Deterministic, L2-normalized dense vector representation combining word tokens,
    stem prefixes, and character trigrams projected via SHA-256 feature hashing.
    Ensures consistent vector dimensions and semantic + morphological similarity
    without external API failures in offline/CI environments.
    """
    vec = [0.0] * dims
    tokens = re.findall(r"[a-zA-Z0-9]{2,}", text.lower())
    features: List[tuple[str, float]] = []

    for tok in tokens:
        features.append((f"w:{tok}", 2.0))
        if len(tok) >= 5:
            features.append((f"p:{tok[:5]}", 1.2))
        if len(tok) >= 4:
            for i in range(len(tok) - 2):
                features.append((f"g:{tok[i:i+3]}", 0.45))

    # Bigrams for phrase-level semantics
    for i in range(len(tokens) - 1):
        features.append((f"b:{tokens[i]}_{tokens[i+1]}", 1.5))

    for feat, weight in features:
        digest = hashlib.sha256(feat.encode("utf-8")).digest()
        idx = int.from_bytes(digest[:4], "little") % dims
        sign = 1.0 if (digest[4] & 1) == 0 else -1.0
        vec[idx] += sign * weight

    return _l2_normalize(vec)


class EmbeddingService:
    """Configurable, batched, dimension-safe embedding provider."""

    def __init__(
        self,
        provider: str | None = None,
        model: str | None = None,
        dimensions: int | None = None,
    ):
        self.provider = provider or settings.EMBEDDING_PROVIDER
        self.model = model or settings.EMBEDDING_MODEL
        self.dimensions = dimensions or settings.EMBEDDING_DIMENSIONS

    def embed_texts(self, texts: Sequence[str], batch_size: int = 32) -> List[List[float]]:
        results: List[List[float]] = []
        for start in range(0, len(texts), batch_size):
            batch = texts[start : start + batch_size]
            for text in batch:
                h = hashlib.sha256(text.encode("utf-8")).hexdigest()
                cache_key = (self.model, h)
                if cache_key in _EMBEDDING_CACHE:
                    vec = _EMBEDDING_CACHE[cache_key]
                else:
                    vec = self._generate_single(text)
                    if len(vec) != self.dimensions:
                        raise ValueError(
                            f"Embedding dimension mismatch: expected {self.dimensions}, got {len(vec)}"
                        )
                    _EMBEDDING_CACHE[cache_key] = vec
                results.append(vec)
        return results

    def embed_query(self, query: str) -> List[float]:
        return self.embed_texts([query])[0]

    def _generate_single(self, text: str) -> List[float]:
        # Optional external OpenAI provider hook with graceful fallback on API failure
        if self.provider == "openai" and settings.OPENAI_API_KEY:
            try:
                import httpx

                resp = httpx.post(
                    "https://api.openai.com/v1/embeddings",
                    headers={"Authorization": f"Bearer {settings.OPENAI_API_KEY}"},
                    json={"model": self.model, "input": text, "dimensions": self.dimensions},
                    timeout=15.0,
                )
                resp.raise_for_status()
                return _l2_normalize(resp.json()["data"][0]["embedding"])
            except Exception:
                # Fall back to deterministic dense embedding on transient upstream outage
                return _local_dense_embed(text, self.dimensions)
        return _local_dense_embed(text, self.dimensions)


def cosine_similarity(a: Sequence[float], b: Sequence[float]) -> float:
    if not a or not b or len(a) != len(b):
        return 0.0
    dot = sum(x * y for x, y in zip(a, b))
    return max(0.0, min(1.0, round(dot, 4)))


def get_embedding_service() -> EmbeddingService:
    return EmbeddingService()
