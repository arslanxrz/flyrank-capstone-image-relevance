import logging

from app.repository import jobs as jobs_repo
from app.repository.db import connect

logger = logging.getLogger("job.alert")


def should_alert(status: str, failed: int) -> bool:
    return status != "done" or failed > 0


def close_job(job_id: int, kind: str, status: str, note: str | None) -> None:
    with connect() as conn:
        jobs_repo.finish(conn, job_id, status, note)
        job = jobs_repo.get_job(conn, job_id)
    if should_alert(status, job["failed"]):
        logger.error("JOB ALERT: %s job %s ended with status=%s, failed items=%s%s",
                     kind, job_id, status, job["failed"], f", note: {note}" if note else "")
    else:
        logger.info("%s job %s finished: %s items done", kind, job_id, job["done"])