import argparse
import json
from pathlib import Path

from app.config import IMAGES_DIR
from app.repository import posts as posts_repo
from app.repository.db import connect
from app.repository.migrate import run_migrations
from app.schemas import PostIn

DATA_DIR = IMAGES_DIR.parent


def check_eval(eval_path: Path, post_ids: set[int]) -> None:
    eval_set = json.loads(eval_path.read_text(encoding="utf-8"))
    problems = []
    for key, file_name in eval_set.items():
        if int(key) not in post_ids:
            problems.append(f"eval file has post {key}, which is not in the posts file")
        if file_name and not (IMAGES_DIR / file_name).exists():
            problems.append(f"post {key}: image {file_name} not found")
    for post_id in sorted(post_ids - {int(k) for k in eval_set}):
        problems.append(f"post {post_id} has no entry in the eval file")
    print("eval file OK" if not problems else "eval file PROBLEMS:\n  " + "\n  ".join(problems))


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--posts", default=str(DATA_DIR / "posts.json"))
    parser.add_argument("--eval", default=str(DATA_DIR / "eval_set.json"))
    parser.add_argument("--no-eval-check", action="store_true")
    args = parser.parse_args()

    run_migrations()
    raw = json.loads(Path(args.posts).read_text(encoding="utf-8"))
    posts = [PostIn(**item) for item in raw]

    counts = {"added": 0, "changed": 0, "unchanged": 0}
    with connect() as conn:
        for post in posts:
            counts[posts_repo.upsert_post(conn, post)] += 1

    print(f"posts found={len(posts)} added={counts['added']} "
          f"changed={counts['changed']} unchanged={counts['unchanged']}")
    if not args.no_eval_check:
        check_eval(Path(args.eval), {post.id for post in posts})


if __name__ == "__main__":
    main()