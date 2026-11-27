CREATE TABLE IF NOT EXISTS reviews (
    id            SERIAL PRIMARY KEY,
    suggestion_id INTEGER NOT NULL REFERENCES suggestions(id) ON DELETE CASCADE,
    decision      TEXT NOT NULL CHECK (decision IN ('approved', 'rejected')),
    note          TEXT,
    created_at    TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS idx_reviews_suggestion ON reviews (suggestion_id, id DESC);