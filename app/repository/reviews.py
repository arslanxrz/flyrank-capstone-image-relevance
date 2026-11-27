def latest_review(conn, suggestion_id: int):
    return conn.execute(
        "SELECT id, decision, note, created_at FROM reviews "
        "WHERE suggestion_id = %s ORDER BY id DESC LIMIT 1",
        (suggestion_id,),
    ).fetchone()

def add_review(conn, suggestion_id: int, decision: str, note:str | None):
    return conn.execute(
        "INSERT INTO reviews (suggestion_id, decision, note) VALUES (%s, %s, %s) "
        "RETURNING id, decision, note, created_at",
        (suggestion_id, decision, note),
    ).fetchone()

def list_reviews(conn, suggestion_id: int) -> list[dict]:
    return conn.execute(
        "SELECT id, decision, note, created_at FROM reviews WHERE suggestion_id = %s ORDER BY id",
        (suggestion_id,),
    ).fetchall()