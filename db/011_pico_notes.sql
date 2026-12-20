BEGIN;
-- Outside the shared payload so a register sync cannot read or overwrite private notes.
ALTER TABLE workspaces ADD COLUMN pico_notes jsonb NOT NULL DEFAULT '{}'::jsonb;
COMMIT;
