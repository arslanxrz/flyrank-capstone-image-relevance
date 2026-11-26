def images_needing_vectors(conn, model: str) -> list[dict]:
    """Tagged images with no vector yet, or a vector from a different model."""
    return conn.execute(
        """
        SELECT i.id, i.file_name, m.subject, m.caption, m.attributes
        FROM images i
        JOIN image_metadata m ON m.image_id = i.id AND m.status IN ('ok', 'low_confidence')
        LEFT JOIN image_vectors v ON v.image_id = i.id
        WHERE v.image_id IS NULL OR v.model <> %s
        ORDER BY i.id
        """,
        (model,),
    ).fetchall()


def posts_needing_vectors(conn, model: str) -> list[dict]:
    return conn.execute(
        """
        SELECT p.id, p.title, p.body
        FROM posts p
        LEFT JOIN post_vectors v ON v.post_id = p.id
        WHERE v.post_id IS NULL OR v.model <> %s
        ORDER BY p.id
        """,
        (model,),
    ).fetchall()


def save_image_vector(conn, image_id: int, model: str, vector: list[float]) -> None:
    conn.execute(
        """
        INSERT INTO image_vectors (image_id, model, vector) VALUES (%s, %s, %s)
        ON CONFLICT (image_id) DO UPDATE
            SET model = EXCLUDED.model, vector = EXCLUDED.vector, created_at = now()
        """,
        (image_id, model, vector),
    )


def save_post_vector(conn, post_id: int, model: str, vector: list[float]) -> None:
    conn.execute(
        """
        INSERT INTO post_vectors (post_id, model, vector) VALUES (%s, %s, %s)
        ON CONFLICT (post_id) DO UPDATE
            SET model = EXCLUDED.model, vector = EXCLUDED.vector, created_at = now()
        """,
        (post_id, model, vector),
    )

def get_post_vector(conn, post_id: int):
    return conn.execute(
        "SELECT model, vector FROM post_vectors WHERE post_id = %s", (post_id,)
    ).fetchone()

def images_with_vectors(conn, model:str) -> list[dict]:
    """Tagged images that have a vector from this model. Low-confidence images are
    included on purpose: the guard rejects them with a visible reason."""

    return conn.execute(
        """
        SELECT i.id, i.file_name, m.subject_key, m.confidence, m.status, v.vector
        FROM images i
        JOIN image_metadata m ON m.image_id = i.id AND m.status IN ('ok', 'low_confidence')
        JOIN image_vectors v ON v.image_id = i.id
        WHERE v.model = %s
        ORDER BY i.id
        """,
        (model, ),
    ).fetchall()