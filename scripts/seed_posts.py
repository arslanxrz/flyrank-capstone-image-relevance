import json

from app.config import IMAGES_DIR
from app.repository import posts as posts_repo
from app.repository.db import connect
from app.repository.migrate import run_migrations
from app.schemas import PostIn

DATA_DIR = IMAGES_DIR.parent


def check_eval(post_ids: set[int]) -> None:
    eval_set = json.loads((DATA_DIR / "eval_set.json").read_text(encoding="utf-8"))
    problems = []
    for key, file_name in eval_set.items():
        if int(key) not in post_ids:
            problems.append(f"eval_set has post {key}, which is not in posts.json")
        if file_name and not (IMAGES_DIR / file_name).exists():
            problems.append(f"eval_set post {key}: image {file_name} not found")
    for post_id in sorted(post_ids - {int(k) for k in eval_set}):
        problems.append(f"post {post_id} has no entry in eval_set.json")
    print("eval_set OK" if not problems else "eval_set PROBLEMS:\n  " + "\n  ".join(problems))


def main() -> None:
    run_migrations()
    raw = json.loads((DATA_DIR / "posts.json").read_text(encoding="utf-8"))
    posts = [PostIn(**item) for item in raw]

    counts = {"added": 0, "changed": 0, "unchanged": 0}
    with connect() as conn:
        for post in posts:
            counts[posts_repo.upsert_post(conn, post)] += 1

    print(f"posts found={len(posts)} added={counts['added']} "
          f"changed={counts['changed']} unchanged={counts['unchanged']}")
    check_eval({post.id for post in posts})


if __name__ == "__main__":
    main()