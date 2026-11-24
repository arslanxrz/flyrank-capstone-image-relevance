import math

from app.services.embeddings import embed_texts, format_document, format_query
from app.services.embeddings import embed_text


def cosine(a, b):
    dot = sum(x * y for x, y in zip(a, b))
    return dot / (math.sqrt(sum(x * x for x in a)) * math.sqrt(sum(y * y for y in b)))


texts = [
    format_query("A red fox trotting through falling snow"),
    format_document("A red fox walks across snow-covered ground.", title="red fox"),
    format_document("A happy dog runs through waves on a beach.", title="dog"),
]

results = [embed_text(t) for t in texts]
failed = [r for r in results if r.vectors is None]
if failed:
    print("FAILED:", failed[0].error)
else:
    vectors = [r.vectors[0] for r in results]
    print(f"vectors={len(vectors)} dims={len(vectors[0])}")
    print(f"post vs fox image: {cosine(vectors[0], vectors[1]):.3f}")
    print(f"post vs dog image: {cosine(vectors[0], vectors[2]):.3f}")
    for r in results:
        print(r.calls[0])