CREATE INDEX IF NOT EXISTS idx_suggestions_image ON suggestions (image_id);
CREATE INDEX IF NOT EXISTS idx_ai_calls_image ON ai_calls (image_id);
CREATE INDEX IF NOT EXISTS idx_ai_calls_post ON ai_calls (post_id);
CREATE INDEX IF NOT EXISTS idx_jobs_kind_status ON jobs (kind, status);