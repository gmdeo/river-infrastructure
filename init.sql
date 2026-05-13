-- Enable extensions
CREATE EXTENSION IF NOT EXISTS postgis;
CREATE EXTENSION IF NOT EXISTS pgcrypto;

-- Analysis jobs table
CREATE TABLE IF NOT EXISTS analysis_jobs (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    catchment_id TEXT NOT NULL,
    catchment_url TEXT,
    status TEXT NOT NULL DEFAULT 'queued',
    progress INT NOT NULL DEFAULT 0,
    models JSONB NOT NULL DEFAULT '[]',
    config JSONB NOT NULL DEFAULT '{}',
    results JSONB DEFAULT NULL,
    message TEXT,
    log JSONB NOT NULL DEFAULT '[]',
    created_at TIMESTAMP NOT NULL DEFAULT NOW(),
    completed_at TIMESTAMP,
    error_message TEXT
);

-- Catchments table with geospatial support
CREATE TABLE IF NOT EXISTS catchments (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    area_ha FLOAT,
    water_body_id TEXT,
    bbox JSONB,
    polygon_geojson JSONB,
    centroid GEOGRAPHY(POINT, 4326),
    created_at TIMESTAMP NOT NULL DEFAULT NOW()
);

-- Model results table
CREATE TABLE IF NOT EXISTS model_results (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    job_id UUID NOT NULL REFERENCES analysis_jobs(id) ON DELETE CASCADE,
    model_type TEXT NOT NULL,
    geojson_url TEXT,
    csv_url TEXT,
    summary_json JSONB,
    created_at TIMESTAMP NOT NULL DEFAULT NOW()
);

-- Create indexes
CREATE INDEX idx_jobs_status ON analysis_jobs(status);
CREATE INDEX idx_jobs_catchment ON analysis_jobs(catchment_id);
CREATE INDEX idx_jobs_catchment_url ON analysis_jobs(catchment_url);
CREATE INDEX idx_results_job ON model_results(job_id);
CREATE INDEX idx_results_model ON model_results(model_type);

-- Insert mock catchments
INSERT INTO catchments (id, name, area_ha, water_body_id, bbox, polygon_geojson, centroid) VALUES
('nadder', 'River Nadder & Wylye', 28500, 'GB108043013650', 
 '{"minX": -2.15, "minY": 50.95, "maxX": -1.70, "maxY": 51.15}',
 '{"type": "Polygon", "coordinates": [[[-2.15, 50.95], [-1.70, 50.95], [-1.70, 51.15], [-2.15, 51.15], [-2.15, 50.95]]]}',
 'SRID=4326;POINT(-1.92 51.08)'),
('avon', 'River Avon (Hampshire)', 178000, 'GB108043022700',
 '{"minX": -2.05, "minY": 50.80, "maxX": -1.40, "maxY": 51.30}',
 '{"type": "Polygon", "coordinates": [[[-2.05, 50.80], [-1.40, 50.80], [-1.40, 51.30], [-2.05, 51.30], [-2.05, 50.80]]]}',
 'SRID=4326;POINT(-1.72 51.05)'),
('thames', 'River Thames (Berkshire)', 990000, 'GB106039023230',
 '{"minX": -1.50, "minY": 51.30, "maxX": -0.60, "maxY": 51.75}',
 '{"type": "Polygon", "coordinates": [[[-1.50, 51.30], [-0.60, 51.30], [-0.60, 51.75], [-1.50, 51.75], [-1.50, 51.30]]]}',
 'SRID=4326;POINT(-1.05 51.52)');
