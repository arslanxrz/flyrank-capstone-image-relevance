import json

from app.config import GEMINI_EMBEDDING_MODEL, IMAGES_DIR
from app.repository import posts as posts_repo
from app.repository import vectors as vectors_repo
from app.repository.db import connect
from app.services.matching import rank_images

DATA_DIR = IMAGES_DIR.parent
TOP = 5


def main() -> None:
    eval_set = json.loads((DATA_DIR / "eval_set.json").read_text(encoding="utf-8"))

    with connect() as conn:
        posts = posts_repo.list_posts(conn)
        images = vectors_repo.images_with_vectors(conn, GEMINI_EMBEDDING_MODEL)
        post_vectors = {p["id"]: vectors_repo.get_post_vector(conn, p["id"]) for p in posts}

    print(f"images with vectors: {len(images)}")
    labeled = hits = 0

    for post in posts:
        stored = post_vectors[post["id"]]
        if stored is None or stored["model"] != GEMINI_EMBEDDING_MODEL:
            print(f"\nPost {post['id']}: no usable vector, run the embed job")
            continue

        correct = eval_set.get(str(post["id"]))
        ranked = rank_images(stored["vector"], images)
        print(f"\nPost {post['id']}: {post['title'][:50]}")
        print(f"  expected subject: {post['expected_subject_key']}   correct image: {correct}")

        for position, cand in enumerate(ranked[:TOP], start=1):
            mark = "  <-- correct" if cand.file_name == correct else ""
            print(f"  {position}. {cand.similarity:.3f}  {cand.file_name:<16} {cand.subject_key:<10} conf={cand.confidence:.2f}{mark}")

        if correct:
            labeled += 1
            names = [c.file_name for c in ranked]
            rank = names.index(correct) + 1
            hits += rank == 1
            if rank > TOP:
                print(f"  correct image is rank {rank} ({ranked[rank - 1].similarity:.3f})")
        else:
            print(f"  no correct image exists, best score is {ranked[0].similarity:.3f}")

    print(f"\nranking only, no guard: correct image first for {hits} of {labeled} labeled posts")


if __name__ == "__main__":
    main()