import time

from app.config import CALL_DELAY_SECONDS, CONF_THRESHOLD, GEMINI_VISION_MODEL, IMAGES_DIR, MAX_CALLS
from app.repository import costs as costs_repo
from app.repository import images as images_repo
from app.repository import jobs as jobs_repo
from app.repository.db import connect
from app.services.costs import cost_usd
from app.services.vision import describe_image
from app.jobs.common import close_job

import logging
logger = logging.getLogger(__name__)


def run_classify_job(job_id: int) -> str:
    status, note = "done", None
    calls_made = 0
    try:
        with connect() as conn:
            pending = images_repo.pending_images(conn)

        for item in pending:
            if calls_made >= MAX_CALLS:
                status, note = "stopped", f"budget guard: reached MAX_CALLS={MAX_CALLS}"
                break

            result = describe_image(IMAGES_DIR / item["file_name"])
            calls_made += len(result.calls)

            # one short transaction per image, so progress is visible while the job runs
            with connect() as conn:
                for rec in result.calls:
                    costs_repo.record_call(
                        conn, "vision", GEMINI_VISION_MODEL, item["id"], None,
                        rec.input_tokens, rec.output_tokens,
                        cost_usd(rec.input_tokens, rec.output_tokens), rec.ok, rec.error,
                    )
                if result.analysis:
                    low = result.analysis.confidence < CONF_THRESHOLD
                    images_repo.save_metadata(
                        conn, item["id"], result.analysis, "low_confidence" if low else "ok"
                    )
                    jobs_repo.bump(conn, job_id, done=1)
                else:
                    images_repo.save_failure(conn, item["id"], result.error or "unknown")
                    jobs_repo.bump(conn, job_id, failed=1)

            time.sleep(CALL_DELAY_SECONDS)
    except Exception as error:
        logger.exception("classify job %s crashed", job_id)
        status, note = "failed", type(error).__name__
    finally:
        close_job(job_id, "classify", status, note)
    return status