-- Analysis jobs table
CREATE TABLE IF NOT EXISTS analysis_jobs (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    catchment_id TEXT,
    catchment_url TEXT,
    status TEXT DEFAULT 'queued',
    progress INT DEFAULT 0,
    models JSONB,
    config JSONB,
    results JSONB,
    created_at TIMESTAMP DEFAULT NOW(),
    completed_at TIMESTAMP
);

-- Catchments table
CREATE TABLE IF NOT EXISTS catchments (
    id TEXT PRIMARY KEY,
    name TEXT,
    area_ha FLOAT,
    water_body_id TEXT,
    bbox JSONB,
    polygon_geojson JSONB
);

-- Model results table
CREATE TABLE IF NOT EXISTS model_results (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    job_id UUID REFERENCES analysis_jobs(id) ON DELETE CASCADE,
    model_type TEXT,
    geojson_url TEXT,
    csv_url TEXT,
    summary_json JSONB,
    created_at TIMESTAMP DEFAULT NOW()
);

-- Indexes for common queries
CREATE INDEX IF NOT EXISTS idx_analysis_jobs_status ON analysis_jobs(status);
CREATE INDEX IF NOT EXISTS idx_analysis_jobs_catchment_id ON analysis_jobs(catchment_id);
CREATE INDEX IF NOT EXISTS idx_analysis_jobs_catchment_url ON analysis_jobs(catchment_url)
    WHERE catchment_url IS NOT NULL;
CREATE INDEX IF NOT EXISTS idx_model_results_job_id ON model_results(job_id);
