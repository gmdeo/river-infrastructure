-- Rollback: Remove orientation and artifacts columns from analysis_jobs table
-- This rolls back migration 003_add_orientation_artifacts.sql

-- Drop indexes created for the new columns
DROP INDEX IF EXISTS idx_analysis_jobs_orientation;
DROP INDEX IF EXISTS idx_analysis_jobs_artifacts;

-- Remove artifacts column
ALTER TABLE analysis_jobs DROP COLUMN IF EXISTS artifacts;

-- Remove orientation column
ALTER TABLE analysis_jobs DROP COLUMN IF EXISTS orientation;