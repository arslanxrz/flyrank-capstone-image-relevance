def create_job(conn, kind: str, total: int) -> int:
    row = conn.execute(
        "INSERT INTO jobs (kind, status, total) VALUES (%s, 'running', %s) RETURNING id",
        (kind, total),
    ).fetchone()
    return row["id"]


def bump(conn, job_id: int, done: int = 0, failed: int = 0) -> None:
    conn.execute(
        "UPDATE jobs SET done = done + %s, failed = failed + %s WHERE id = %s",
        (done, failed, job_id),
    )


def finish(conn, job_id: int, status: str, note: str | None) -> None:
    conn.execute(
        "UPDATE jobs SET status = %s, note = %s, finished_at = now() WHERE id = %s",
        (status, note, job_id),
    )


def get_job(conn, job_id: int):
    return conn.execute("SELECT * FROM jobs WHERE id = %s", (job_id,)).fetchone()


# def running_job(conn):
#     return conn.execute(
#         "SELECT id FROM jobs WHERE kind = 'classify' AND status = 'running' LIMIT 1"
#     ).fetchone()

def running_job(conn, kind: str):
    return conn.execute(
        "SELECT id FROM jobs WHERE kind = %s AND status = 'running' LIMIT 1", (kind,)
    ).fetchone()


def fail_stale(conn) -> None:
    """A job still 'running' at startup was killed mid-way."""
    conn.execute(
        "UPDATE jobs SET status = 'failed', note = 'interrupted by restart', finished_at = now() "
        "WHERE status = 'running'"
    )