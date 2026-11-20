def record_call(conn, kind: str, model: str, image_id: int | None, post_id: int | None,
                input_tokens: int, output_tokens: int, cost: float, ok: bool,
                error: str | None) -> None:
    conn.execute(
        """
        INSERT INTO ai_calls
            (kind, model, image_id, post_id, input_tokens, output_tokens, cost_usd, ok, error)
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
        """,
        (kind, model, image_id, post_id, input_tokens, output_tokens, cost, ok, error),
    )


def list_calls(conn, limit: int = 200) -> list[dict]:
    return conn.execute(
        "SELECT id, kind, model, image_id, post_id, input_tokens, output_tokens, "
        "cost_usd, ok, error, created_at FROM ai_calls ORDER BY id DESC LIMIT %s",
        (limit,),
    ).fetchall()


def totals(conn) -> dict:
    return conn.execute(
        "SELECT count(*) AS calls, COALESCE(sum(cost_usd), 0) AS total_usd FROM ai_calls"
    ).fetchone()