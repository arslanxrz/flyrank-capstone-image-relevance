def save_suggestion(conn, post_id: int, image_id: int, similarity: float,
                    verdict: str, reason: str) -> int:
    row = conn.execute(
        """
        INSERT INTO suggestions (post_id, image_id, similarity, verdict, reason)
        VALUES (%s, %s, %s, %s, %s)
        ON CONFLICT (post_id, image_id) DO UPDATE
            SET similarity = EXCLUDED.similarity,
                verdict = EXCLUDED.verdict,
                reason = EXCLUDED.reason,
                created_at = now()
        RETURNING id
        """,
        (post_id, image_id, similarity, verdict, reason),
    ).fetchone()
    return row["id"]

def get_suggestion(conn, suggestion_id: int):
    return conn.execute(
        "SELECT id, post_id, image_id, similarity, verdict, reason FROM suggestions WHERE id = %s",
        (suggestion_id,),
        ).fetchone()

def get_suggestion_detail(conn, suggestion_id: int):
    return conn.execute(
        """
        SELECT s.id, s.post_id, s.image_id, s.similarity, s.verdict, s.reason, s.created_at,
               p.title AS post_title, p.expected_subject_key,
               i.file_name,
               m.subject, m.subject_key, m.category, m.caption, m.attributes,
               m.confidence, m.status AS image_status
        FROM suggestions s
        JOIN posts p ON p.id = s.post_id
        JOIN images i ON i.id = s.image_id
        JOIN image_metadata m ON m.image_id = i.id
        WHERE s.id = %s
        """,
        (suggestion_id,),
    ).fetchone()