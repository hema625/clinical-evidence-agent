-- Runs once, on first `docker compose up` of an empty pgdata volume.
-- The vector extension must exist before any table can declare a vector column, so it
-- is created here rather than in application code that would need superuser rights.
CREATE EXTENSION IF NOT EXISTS vector;
