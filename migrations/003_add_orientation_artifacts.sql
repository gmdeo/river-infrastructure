-- Migration: Add orientation and artifacts columns to analysis_jobs table
-- This adds support for tracking segment orientation and artifacts throughout job lifecycle

-- Add orientation column (text, can be extended to JSONB if needed)
ALTER TABLE analysis_jobs ADD COLUMN IF NOT EXISTS orientation TEXT;

-- Add artifacts column (JSONB to store artifact metadata)
ALTER TABLE analysis_jobs ADD COLUMN IF NOT EXISTS artifacts JSONB DEFAULT '{}';

-- Add indexes for the new columns
CREATE INDEX IF NOT EXISTS idx_analysis_jobs_orientation ON analysis_jobs(orientation) WHERE orientation IS NOT NULL;
CREATE INDEX IF NOT EXISTS idx_analysis_jobs_artifacts ON analysis_jobs USING GIN(artifacts) WHERE artifacts IS NOT NULL;

-- Add comment documentation
COMMENT ON COLUMN analysis_jobs.orientation IS 'Orientation information for created segments (river flow direction)';
COMMENT ON COLUMN analysis_jobs.artifacts IS 'Artifact metadata stored in object storage (MinIO), bucket and keys for output files';