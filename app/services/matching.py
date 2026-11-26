import math
from dataclasses import dataclass

@dataclass(frozen=True)
class Candidate:
    image_id: int
    file_name: str
    subject_key: str
    confidence: float
    similarity: float

def cosine_similarity(a: list[float], b: list[float]) -> float:
    if len(a) != len(b):
        raise ValueError(f"vector sizes differ: {len(a)} and {len(b)}")
    norm_a = math.sqrt(sum(x * x for x in a))
    norm_b = math.sqrt(sum(y * y for y in b))
    if norm_a == 0 or norm_b == 0:
        return 0.0
    return sum(x * y for x, y in zip(a, b)) / (norm_a * norm_b)

def rank_images(post_vector: list[float], images: list[dict]) -> list[Candidate]:
    """images: dicts with id, file_name, subject_key, confidence, vector. Best match first."""
    candidates = [
        Candidate(
            image_id=img["id"],
            file_name=img["file_name"],
            subject_key=img["subject_key"],
            confidence=img["confidence"],
            similarity=cosine_similarity(post_vector, img["vector"]),
        )
        for img in images
    ]
    return sorted(candidates, key=lambda c: (-c.similarity, c.file_name))