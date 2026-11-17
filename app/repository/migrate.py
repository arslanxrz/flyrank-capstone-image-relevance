from pathlib import Path

import psycopg

from app.config import DATABASE_URL

MIGRATIONS_DIR = Path(__file__).resolve().parents[2] / "migrations"

def run_migrations() -> None:
    with psycopg.connect(DATABASE_URL , connect_timeout=5) as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS schema_migrations (
                filename   TEXT PRIMARY KEY,
                applied_at TIMESTAMPTZ NOT NULL DEFAULT now()
            )
            """
        )
        applied = {row[0] for row in conn.execute("SELECT filename FROM schema_migrations")}

        for path in sorted(MIGRATIONS_DIR.glob("*.sql")):
            if path.name in applied:
                continue
            conn.execute(path.read_text(encoding="utf-8"))
            conn.execute("INSERT INTO schema_migrations (filename) VALUES (%s)", (path.name,))
            print(f"MIGRATION applied: {path.name}")

