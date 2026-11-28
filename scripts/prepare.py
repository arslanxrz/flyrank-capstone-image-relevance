import logging
import sys

from app.jobs.batch import run_classify_job
from app.jobs.embed import pending_work, run_embed_job
from app.jobs.subjects import run_subject_job
from app.repository import images as images_repo
from app.repository import jobs as jobs_repo
from app.repository import posts as posts_repo
from app.repository.db import connect
from scripts import seed, seed_posts

logging.basicConfig(level=logging.INFO)


def stage(name: str, kind: str, count_pending, runner) -> bool:
    with connect() as conn:
        total = count_pending(conn)
        if total == 0:
            print(f"{name}: nothing to do")
            return True
        job_id = jobs_repo.create_job(conn, kind, total)
    print(f"{name}: {total} to do ...", flush=True)
    status = runner(job_id)
    with connect() as conn:
        job = jobs_repo.get_job(conn, job_id)
    print(f"{name}: {status} (done={job['done']}, failed={job['failed']})", flush=True)
    return status == "done" and job["failed"] == 0


def main() -> None:
    seed.main()
    seed_posts.main()
    steps = [
        ("tag images", "classify", lambda c: len(images_repo.pending_images(c)), run_classify_job),
        ("find post subjects", "subjects", lambda c: len(posts_repo.posts_needing_subject(c)), run_subject_job),
        ("embed images and posts", "embed", lambda c: len(pending_work(c)), run_embed_job),
    ]
    for step in steps:
        if not stage(*step):
            print("Not finished (rate limit, budget or errors). Run the same command again: it continues where it stopped.")
            sys.exit(1)
    print("Ready: all images tagged, all posts and images embedded.")


if __name__ == "__main__":
    main()