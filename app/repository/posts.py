def upsert_post(conn, post) -> str:
    """Returns 'added', 'changed' or 'unchanged'."""
    row = conn.execute(
        """
        INSERT INTO posts (id, title, body) VALUES (%s, %s, %s)
        ON CONFLICT (id) DO UPDATE
            SET title = EXCLUDED.title,
                body = EXCLUDED.body,
                expected_subject_key = NULL
            WHERE posts.title IS DISTINCT FROM EXCLUDED.title
               OR posts.body IS DISTINCT FROM EXCLUDED.body
        RETURNING (xmax = 0) AS inserted
        """,
        (post.id, post.title, post.body),
    ).fetchone()

    if row is None:
        return "unchanged"
    if row["inserted"]:
        return "added"
    # the text changed, so the old vector no longer describes this post
    conn.execute("DELETE FROM post_vectors WHERE post_id = %s", (post.id,))
    return "changed"


def list_posts(conn) -> list[dict]:
    return conn.execute("SELECT * FROM posts ORDER BY id").fetchall()


def get_post(conn, post_id: int):
    return conn.execute("SELECT * FROM posts WHERE id = %s", (post_id,)).fetchone()

def posts_needing_subject(conn) -> list[dict]:
    return conn.execute(
        "SELECT id, title, body FROM posts WHERE expected_subject_key IS NULL ORDER BY id"
    ).fetchall()


def save_expected_subject(conn, post_id: int, subject_key: str) -> None:
    conn.execute(
        "UPDATE posts SET expected_subject_key = %s WHERE id = %s", (subject_key, post_id)
    )