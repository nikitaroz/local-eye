import hashlib
import math

EMBEDDING_DIMENSIONS = 1536


def deterministic_embedding(text: str, dimensions: int = EMBEDDING_DIMENSIONS) -> list[float]:
    """Small local embedding substitute for fixture tests and offline dev retrieval."""
    vector = [0.0] * dimensions
    terms = [term.strip(".,;:()[]{}!?\"'").lower() for term in text.split()]
    for term in terms:
        if not term:
            continue
        digest = hashlib.sha256(term.encode("utf-8")).digest()
        index = int.from_bytes(digest[:4], "big") % dimensions
        sign = 1.0 if digest[4] % 2 == 0 else -1.0
        vector[index] += sign

    norm = math.sqrt(sum(value * value for value in vector))
    if norm == 0:
        return vector
    return [value / norm for value in vector]


def vector_literal(vector: list[float]) -> str:
    return "[" + ",".join(f"{value:.8f}" for value in vector) + "]"
