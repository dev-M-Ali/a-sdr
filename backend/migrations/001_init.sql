-- Memory store v1 (D-019).
-- Rules for every migration file:
-- - Additive only while dev and prod share one database (D-024).
-- - Never edit a file once it has been applied anywhere: its version is recorded and won't rerun.
-- - All pending files run in one transaction, so no CREATE INDEX CONCURRENTLY or similar.

-- One row per chat; the public chat list (D-020).
CREATE TABLE sessions (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    title text NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX sessions_created_at_idx ON sessions (created_at DESC);

-- Run history: every message, agent event and artifact of a chat, in order.
-- An artifact's reference is its row id (engineering.md, orchestration rule 7).
CREATE TABLE run_history (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    session_id uuid NOT NULL REFERENCES sessions (id) ON DELETE CASCADE,
    agent text NOT NULL,
    kind text NOT NULL,
    data jsonb NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX run_history_session_idx ON run_history (session_id, id);

-- Shared knowledge, keyed by kind and subject. Only the main agent writes it (D-019);
-- `version` lets work record what it was based on (`based_on: kind@version`).
CREATE TABLE knowledge (
    kind text NOT NULL,
    subject text NOT NULL,
    version integer NOT NULL DEFAULT 1,
    data jsonb NOT NULL,
    updated_at timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (kind, subject)
);
