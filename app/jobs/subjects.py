import logging
import time

from app.config import CALL_DELAY_SECONDS, GEMINI_TEXT_MODEL, MAX_CALLS
from app.repository import costs as costs_repo
from app.repository import jobs as jobs_repo
from app.repository import posts as posts_repo
from app.repository.db import connect
from app.services.costs import cost_usd
from app.services.post_subject import extract_subject
from app.jobs.common import close_job

logger = logging.getLogger(__name__)


def run_subject_job(job_id: int) -> str:
    status, note = "done", None
    calls_made = 0
    rate_limited_in_a_row = 0
    try:
        with connect() as conn:
            pending = posts_repo.posts_needing_subject(conn)

        for post in pending:
            if calls_made >= MAX_CALLS:
                status, note = "stopped", f"budget guard: reached MAX_CALLS={MAX_CALLS}"
                break

            result = extract_subject(post["title"], post["body"])
            calls_made += len(result.calls)

            with connect() as conn:
                for rec in result.calls:
                    costs_repo.record_call(
                        conn, "text", GEMINI_TEXT_MODEL, None, post["id"],
                        rec.input_tokens, rec.output_tokens,
                        cost_usd(rec.input_tokens, rec.output_tokens), rec.ok, rec.error,
                    )

            with connect() as conn:
                if result.subject_key:
                    posts_repo.save_expected_subject(conn, post["id"], result.subject_key)
                    jobs_repo.bump(conn, job_id, done=1)
                else:
                    jobs_repo.bump(conn, job_id, failed=1)

            rate_limited_in_a_row = rate_limited_in_a_row + 1 if result.rate_limited else 0
            if rate_limited_in_a_row >= 2:
                status, note = "stopped", "rate limited by the API; retry later"
                break

            time.sleep(CALL_DELAY_SECONDS)
    except Exception as error:
        logger.exception("subject job %s crashed", job_id)
        status, note = "failed", type(error).__name__
    finally:
        close_job(job_id, "classify", status, note)
    return status