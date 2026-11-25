ALTER TABLE ai_calls DROP CONSTRAINT IF EXISTS ai_calls_kind_check;
ALTER TABLE ai_calls
    ADD CONSTRAINT ai_calls_kind_check CHECK (kind IN ('vision', 'embedding', 'text'));