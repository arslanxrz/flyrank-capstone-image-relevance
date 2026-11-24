CREATE TABLE IF NOT EXISTS posts (
    id                   INTEGER PRIMARY KEY,
    title                TEXT NOT NULL,
    body                 TEXT NOT NULL,
    expected_subject_key TEXT,
    created_at           TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS image_vectors (
    image_id   INTEGER PRIMARY KEY REFERENCES images(id) ON DELETE CASCADE,
    model      TEXT NOT NULL,
    vector     DOUBLE PRECISION[] NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS post_vectors (
    post_id    INTEGER PRIMARY KEY REFERENCES posts(id) ON DELETE CASCADE,
    model      TEXT NOT NULL,
    vector     DOUBLE PRECISION[] NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS suggestions (
    id         SERIAL PRIMARY KEY,
    post_id    INTEGER NOT NULL REFERENCES posts(id) ON DELETE CASCADE,
    image_id   INTEGER NOT NULL REFERENCES images(id) ON DELETE CASCADE,
    similarity DOUBLE PRECISION NOT NULL,
    verdict    TEXT NOT NULL CHECK (verdict IN ('accepted', 'rejected')),
    reason     TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (post_id, image_id)
);

ALTER TABLE ai_calls
    ADD CONSTRAINT fk_ai_calls_post FOREIGN KEY (post_id) REFERENCES posts(id) ON DELETE SET NULL;