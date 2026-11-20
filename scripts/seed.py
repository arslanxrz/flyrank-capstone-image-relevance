from app.config import IMAGES_DIR
from app.repository.db import connect
from app.repository.migrate import run_migrations

EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp"}


def main() -> None:
    run_migrations()
    files = sorted(p.name for p in IMAGES_DIR.iterdir() if p.suffix.lower() in EXTENSIONS)
    added = 0
    with connect() as conn:
        for name in files:
            cursor = conn.execute(
                "INSERT INTO images (file_name) VALUES (%s) ON CONFLICT (file_name) DO NOTHING",
                (name,),
            )
            added += cursor.rowcount
    print(f"images found={len(files)} added={added}")


if __name__ == "__main__":
    main()