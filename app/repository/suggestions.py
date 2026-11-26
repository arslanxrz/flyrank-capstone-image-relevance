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