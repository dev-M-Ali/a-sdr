-- Recorded demo run (M6, D-057). Additive only (D-024).

-- A chat with a label is a recorded run: listed first under its label and read-only (no new
-- messages). Only scripts/pin_recorded.py sets or clears it.
ALTER TABLE sessions ADD COLUMN recorded_label text;
