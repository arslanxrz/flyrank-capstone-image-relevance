import logging
import time

from app.config import EMBED_DELAY_SECONDS, GEMINI_EMBEDDING_MODEL, MAX_CALLS
from app.repository import costs as costs_repo
from app.repository import jobs as jobs_repo
from app.repository import vectors as vectors_repo
from app.repository.db import connect
from app.services.costs import cost_usd
from app.services.embeddings import embed_text, image_text, post_text
from app.jobs.common import close_job

logger = logging.getLogger(__name__)


def pending_work(conn) -> list[tuple[str, int, str]]:
    images = vectors_repo.images_needing_vectors(conn, GEMINI_EMBEDDING_MODEL)
    posts = vectors_repo.posts_needing_vectors(conn, GEMINI_EMBEDDING_MODEL)
    return (
        [("image", row["id"], image_text(row)) for row in images]
        + [("post", row["id"], post_text(row)) for row in posts]
    )


def run_embed_job(job_id: int) -> str:
    status, note = "done", None
    calls_made = 0
    rate_limited_in_a_row = 0
    try:
        with connect() as conn:
            work = pending_work(conn)

        for kind, item_id, text in work:
            if calls_made >= MAX_CALLS:
                status, note = "stopped", f"budget guard: reached MAX_CALLS={MAX_CALLS}"
                break

            result = embed_text(text)
            calls_made += len(result.calls)

            # 1) always record what was spent
            with connect() as conn:
                for rec in result.calls:
                    costs_repo.record_call(
                        conn, "embedding", GEMINI_EMBEDDING_MODEL,
                        item_id if kind == "image" else None,
                        item_id if kind == "post" else None,
                        rec.input_tokens, 0, cost_usd(rec.input_tokens, 0), rec.ok, rec.error,
                    )

            # 2) then save the vector
            with connect() as conn:
                if result.vectors:
                    save = (vectors_repo.save_image_vector if kind == "image"
                            else vectors_repo.save_post_vector)
                    save(conn, item_id, GEMINI_EMBEDDING_MODEL, result.vectors[0])
                    jobs_repo.bump(conn, job_id, done=1)
                else:
                    jobs_repo.bump(conn, job_id, failed=1)

            rate_limited_in_a_row = rate_limited_in_a_row + 1 if result.rate_limited else 0
            if rate_limited_in_a_row >= 2:
                status, note = "stopped", "rate limited by the API; retry later"
                break

            time.sleep(EMBED_DELAY_SECONDS)
    except Exception as error:
        logger.exception("embed job %s crashed", job_id)
        status, note = "failed", type(error).__name__
    finally:
        close_job(job_id, "classify", status, note)
    return status