-- Migration: add catchment_url support to analysis_jobs
-- Purpose: preserve and persist custom geometry URL passed by API clients

ALTER TABLE analysis_jobs
ADD COLUMN IF NOT EXISTS catchment_url TEXT;

CREATE INDEX IF NOT EXISTS idx_analysis_jobs_catchment_url
ON analysis_jobs(catchment_url)
WHERE catchment_url IS NOT NULL;

COMMENT ON COLUMN analysis_jobs.catchment_url IS
'Optional custom catchment geometry source URL supplied at analysis start';
