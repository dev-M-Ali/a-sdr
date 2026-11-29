-- Timers (M5, D-054). Additive only (D-024).

-- A prompt the main agent scheduled for later. Public, like chats (D-020): any visitor can run
-- it once it is due (or earlier, "Run now"). Due times are UTC. A timer left `pending` more than
-- 24 h past its due time has expired: it is never listed, counted against the cap or run.
CREATE TABLE timers (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    session_id uuid NOT NULL REFERENCES sessions (id) ON DELETE CASCADE, -- the chat that set it
    run_id uuid REFERENCES runs (id) ON DELETE SET NULL, -- the run that set it
    label text NOT NULL,
    prompt text NOT NULL,
    due_at timestamptz NOT NULL,
    new_chat boolean NOT NULL DEFAULT false,
    status text NOT NULL DEFAULT 'pending', -- pending | ran
    ran_at timestamptz,
    ran_session_id uuid REFERENCES sessions (id) ON DELETE SET NULL, -- where it ran
    created_at timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX timers_status_due_idx ON timers (status, due_at);
