def pending_images(conn) -> list[dict]:
    """Images with no result yet, or whose last attempt failed."""
    return conn.execute(
        """
        SELECT i.id, i.file_name
        FROM images i
        LEFT JOIN image_metadata m ON m.image_id = i.id
        WHERE m.id IS NULL OR m.status = 'failed'
        ORDER BY i.id
        """
    ).fetchall()


def save_metadata(conn, image_id: int, analysis, status: str) -> None:
    conn.execute(
        """
        INSERT INTO image_metadata
            (image_id, subject, subject_key, category, attributes, caption, confidence, status, error)
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, NULL)
        ON CONFLICT (image_id) DO UPDATE SET
            subject = EXCLUDED.subject, subject_key = EXCLUDED.subject_key,
            category = EXCLUDED.category, attributes = EXCLUDED.attributes,
            caption = EXCLUDED.caption, confidence = EXCLUDED.confidence,
            status = EXCLUDED.status, error = NULL
        """,
        (image_id, analysis.subject, analysis.subject_key, analysis.category,
         analysis.attributes, analysis.caption, analysis.confidence, status),
    )


def save_failure(conn, image_id: int, error: str) -> None:
    conn.execute(
        """
        INSERT INTO image_metadata (image_id, status, error)
        VALUES (%s, 'failed', %s)
        ON CONFLICT (image_id) DO UPDATE SET status = 'failed', error = EXCLUDED.error
        """,
        (image_id, error),
    )