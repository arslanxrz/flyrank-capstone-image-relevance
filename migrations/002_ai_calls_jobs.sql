CREATE TABLE IF NOT EXISTS ai_calls (
    id            SERIAL PRIMARY KEY,
    kind          TEXT NOT NULL CHECK (kind IN ('vision', 'embedding')),
    model         TEXT NOT NULL,
    image_id      INTEGER REFERENCES images(id) ON DELETE SET NULL,
    post_id       INTEGER,
    input_tokens  INTEGER,
    output_tokens INTEGER,
    cost_usd      NUMERIC(12, 6) NOT NULL DEFAULT 0,
    ok            BOOLEAN NOT NULL,
    error         TEXT,
    created_at    TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS idx_ai_calls_created_at ON ai_calls(created_at);

CREATE TABLE IF NOT EXISTS jobs (
    id          SERIAL PRIMARY KEY,
    kind        TEXT NOT NULL,
    status      TEXT NOT NULL CHECK (status IN ('running', 'done', 'stopped', 'failed')),
    total       INTEGER NOT NULL DEFAULT 0,
    done        INTEGER NOT NULL DEFAULT 0,
    failed      INTEGER NOT NULL DEFAULT 0,
    note        TEXT,
    started_at  TIMESTAMPTZ NOT NULL DEFAULT now(),
    finished_at TIMESTAMPTZ
);