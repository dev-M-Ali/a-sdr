-- Run engine (M1, D-042). Additive only (D-024).

-- One row per agent run (one per user message). A `running` run counts as interrupted only
-- once it is past `deadline_at` plus a margin: dev and prod share this database, and deploys
-- briefly overlap two servers, so a server never marks another server's runs dead.
CREATE TABLE runs (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    session_id uuid NOT NULL REFERENCES sessions (id) ON DELETE CASCADE,
    status text NOT NULL DEFAULT 'running',
    created_at timestamptz NOT NULL DEFAULT now(),
    deadline_at timestamptz NOT NULL,
    finished_at timestamptz,
    usage jsonb NOT NULL DEFAULT '{}'::jsonb
);
CREATE INDEX runs_session_idx ON runs (session_id, created_at DESC);
CREATE INDEX runs_created_at_idx ON runs (created_at DESC);

-- Public events belong to a run (null for rows written before M1).
ALTER TABLE run_history ADD COLUMN run_id uuid REFERENCES runs (id) ON DELETE CASCADE;
-- Daily counts by event kind (searches per day).
CREATE INDEX run_history_kind_created_idx ON run_history (kind, created_at);
