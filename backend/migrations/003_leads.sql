-- Lead Finder (M3, D-050). Additive only (D-024).

-- A cost cache of Hunter's Domain Search, one row per domain: the masked candidates fetched so
-- far, in Hunter's order. Never memory: no agent reads it as knowledge. Raw emails are never
-- stored (they are masked before this table sees them).
CREATE TABLE lead_cache (
    domain text PRIMARY KEY,
    fetched_at timestamptz NOT NULL DEFAULT now(),
    contacts jsonb NOT NULL DEFAULT '[]'::jsonb,
    next_offset integer NOT NULL DEFAULT 0, -- Hunter's offset for the next call
    exhausted boolean NOT NULL DEFAULT false -- Hunter has nothing more for this domain
);

-- One row per fresh (uncached) Hunter call, for the daily cap.
CREATE TABLE lead_lookups (
    id bigserial PRIMARY KEY,
    domain text NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX lead_lookups_created_idx ON lead_lookups (created_at);
