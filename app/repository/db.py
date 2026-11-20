import psycopg
from psycopg.rows import dict_row

from app.config import DATABASE_URL

def connect() ->psycopg.Connection:
    """Use as `with connect() as conn:`. Commits on success, rolls back on error."""
    return psycopg.connect(DATABASE_URL, row_factory=dict_row, connect_timeout=5)

