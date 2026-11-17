CREATE TABLE IF NOT EXISTS images (
    id          SERIAL PRIMARY KEY,
    file_name   TEXT NOT NULL UNIQUE,
    created_at  TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS image_metadata (
    id          SERIAL PRIMARY KEY,
    image_id    INTEGER NOT NULL UNIQUE REFERENCES images(id) ON DELETE CASCADE,
    subject     TEXT,
    subject_key TEXT,
    category    TEXT,
    attributes  TEXT[],
    caption     TEXT,
    confidence  DOUBLE PRECISION,
    status      TEXT NOT NULL CHECK (status IN ('ok', 'low_confidence', 'failed')),
    error       TEXT,
    created_at  TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS idx_image_metadata_status ON image_metadata(status);