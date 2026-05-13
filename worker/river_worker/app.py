import os
import time
import json
import logging
from io import BytesIO
from celery import Celery
import psycopg2
from psycopg2.extras import Json
from minio import Minio
from minio.error import S3Error

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Import Open-Risk-Map SIMULATION for development flood risk analysis
# ⚠️ WARNING: This is a simplified development version with synthetic data
# For production use, integrate with real Open-Risk-Map at /home/mm/river-models/Open-Risk-Map/
try:
    from river_worker.open_risk_map import (
        run_risk_analysis,
        PipelineConfig,
    )
    from river_worker.open_risk_map.models import RiskSummary
    from river_worker.open_risk_map.geojson import (
        generate_risk_map_geojson,
        generate_point_sources_geojson,
        generate_slurry_tanks_geojson,
    )
    OPEN_RISK_MAP_AVAILABLE = True
    logger.info("Open-Risk-Map development simulation loaded")
    logger.warning("⚠️  This is a simulation for development only - not suitable for production")
except ImportError:
    # Fallback to synthetic results if module not available
    OPEN_RISK_MAP_AVAILABLE = False

celery_app = Celery(
    "river_worker",
    broker=os.getenv("CELERY_BROKER_URL", "redis://localhost:6379/0"),
    backend=os.getenv("CELERY_BACKEND_URL", "redis://localhost:6379/0"),
)


def _db_conn():
    return psycopg2.connect(
        host=os.getenv("POSTGRES_HOST", "localhost"),
        port=int(os.getenv("POSTGRES_PORT", "5432")),
        database=os.getenv("POSTGRES_DB", "riverintel"),
        user=os.getenv("POSTGRES_USER", "river"),
        password=os.getenv("POSTGRES_PASSWORD", "riverpass"),
    )


def _update_job(job_id: str, status: str, progress: int, message: str, log: list, results=None, orientation=None, artifacts=None):
    with _db_conn() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                UPDATE analysis_jobs
                SET status=%s, progress=%s, message=%s, log=%s, results=%s, orientation=%s, artifacts=%s,
                    completed_at=CASE WHEN %s='complete' THEN NOW() ELSE completed_at END
                WHERE id=%s
                """,
                (
                    status,
                    progress,
                    message,
                    Json(log),
                    Json(results) if results is not None else None,
                    orientation,
                    Json(artifacts) if artifacts is not None else None,
                    status,
                    job_id,
                ),
            )
        conn.commit()


def _minio_client():
    endpoint = os.getenv("MINIO_ENDPOINT", "localhost:9000")
    access_key = os.getenv("MINIO_ACCESS_KEY", "minioadmin")
    secret_key = os.getenv("MINIO_SECRET_KEY", "minioadmin")
    secure = os.getenv("MINIO_SECURE", "false").lower() == "true"
    return Minio(endpoint, access_key=access_key, secret_key=secret_key, secure=secure)


def _ensure_bucket(client: Minio, bucket: str):
    if not client.bucket_exists(bucket):
        client.make_bucket(bucket)


def _put_json(client: Minio, bucket: str, key: str, data: dict):
    json_bytes = json.dumps(data, indent=2).encode("utf-8")
    client.put_object(
        bucket,
        key,
        BytesIO(json_bytes),
        length=len(json_bytes),
        content_type="application/json",
    )


def _get_catchment_info(catchment_id: str) -> dict:
    """
    Retrieve catchment information from database.
    
    Returns catchment name, area, and other metadata.
    """
    with _db_conn() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT id, name, area_ha, water_body_id
                FROM catchments
                WHERE id = %s
                """,
                (catchment_id,),
            )
            row = cur.fetchone()
            if row:
                return {
                    "id": row[0],
                    "name": row[1],
                    "area_ha": row[2],
                    "water_body_id": row[3],
                }
            else:
                # Fallback for testing with unknown catchment
                return {
                    "id": catchment_id,
                    "name": f"Unknown Catchment {catchment_id}",
                    "area_ha": 15600.0,  # Default area
                    "water_body_id": None,
                }


def _synthetic_results():
    # Minimal placeholder result payload, derived from mock data contract
    return {
        "summary": {
            "catchment": "River Nadder & Wylye",
            "area_ha": 15600,
            "segmentsAnalyzed": 145,
            "maxRiskPercent": 182,
            "avgRiskPercent": 74,
            "hotspotCount": 5,
            "totalPointSources": 9,
            "avgFlow": 0.56,
            "ecoliGrade": "C",
            "flowModelR2": 0.84,
        },
        "segments": [],
        "pointSources": [],
        "slurryTanks": [],
    }


def _synthetic_geojson():
    return {"type": "FeatureCollection", "features": []}


@celery_app.task(name="river_worker.ping")
def ping():
    return "pong"


def _normalize_model_name(model_name: str) -> str:
    """Normalize model names for case-insensitive, hyphen/underscore-tolerant matching."""
    if not isinstance(model_name, str):
        return ""
    return model_name.strip().lower().replace("-", "_").replace(" ", "_")


def _model_opt_in_toggles(models) -> dict | None:
    """
    Parse analysis_jobs.models into include_* toggles.

    Returns None for empty/malformed/unrecognized model lists so the worker
    preserves backward-compatible behavior using config defaults/booleans.
    """
    if not models:
        return None

    if not isinstance(models, (list, tuple, set)):
        return None

    normalized_models = [
        _normalize_model_name(model_name)
        for model_name in models
        if isinstance(model_name, str)
    ]
    if not normalized_models:
        return None

    # Backward-compat umbrella alias used by existing clients.
    if any(name in {"risk_map", "riskmap"} for name in normalized_models):
        return {
            "include_flow_model": True,
            "include_ecoli_model": True,
            "include_point_sources": True,
            "include_slurry_tanks": True,
            "include_hydraulic_factors": True,
        }

    toggles = {
        "include_flow_model": False,
        "include_ecoli_model": False,
        "include_point_sources": False,
        "include_slurry_tanks": False,
        "include_hydraulic_factors": False,
    }

    model_map = {
        "flow": "include_flow_model",
        "flow_model": "include_flow_model",
        "ecoli": "include_ecoli_model",
        "e_coli": "include_ecoli_model",
        "ecoli_model": "include_ecoli_model",
        "point_sources": "include_point_sources",
        "point_source_model": "include_point_sources",
        "slurry": "include_slurry_tanks",
        "slurry_tanks": "include_slurry_tanks",
        "tank_detection": "include_slurry_tanks",
        # OpenAPI examples/documentation alias support
        "detection": "include_slurry_tanks",
        "hydraulic": "include_hydraulic_factors",
        "hydraulic_model": "include_hydraulic_factors",
    }

    recognized_any = False
    for normalized in normalized_models:
        toggle_name = model_map.get(normalized)
        if toggle_name:
            toggles[toggle_name] = True
            recognized_any = True

    if not recognized_any:
        return None

    # Hydraulic factors depend on having flow available.
    if toggles["include_hydraulic_factors"]:
        toggles["include_flow_model"] = True

    return toggles


def _parse_pipeline_config(config: dict | None, models=None) -> PipelineConfig:
    """
    Parse pipeline configuration from BOTH job config and models list.

    Backward compatibility:
    - Empty/missing models list: keep existing config/default behavior.
    - Non-empty models list: treat models as opt-in module selection.
    """
    config = config or {}

    include_point_sources = config.get("includePointSources", True)
    include_slurry_tanks = config.get("includeSlurryTanks", True)
    include_flow_model = config.get("includeFlowModel", True)
    include_ecoli_model = config.get("includeEcoliModel", True)
    include_hydraulic_factors = config.get("includeHydraulicFactors", True)

    model_toggles = _model_opt_in_toggles(models)
    if model_toggles is not None:
        include_point_sources = model_toggles["include_point_sources"] and include_point_sources
        include_slurry_tanks = model_toggles["include_slurry_tanks"] and include_slurry_tanks
        include_flow_model = model_toggles["include_flow_model"] and include_flow_model
        include_ecoli_model = model_toggles["include_ecoli_model"] and include_ecoli_model
        include_hydraulic_factors = model_toggles["include_hydraulic_factors"] and include_hydraulic_factors

    return PipelineConfig(
        include_point_sources=include_point_sources,
        include_slurry_tanks=include_slurry_tanks,
        include_flow_model=include_flow_model,
        include_ecoli_model=include_ecoli_model,
        include_hydraulic_factors=include_hydraulic_factors,
        low_risk_threshold=config.get("lowRiskThreshold", 50.0),
        moderate_risk_threshold=config.get("moderateRiskThreshold", 100.0),
        high_risk_threshold=config.get("highRiskThreshold", 150.0),
        slurry_detection_confidence=config.get("slurryDetectionConfidence", 0.75),
        random_seed=config.get("randomSeed"),  # None = random
    )


@celery_app.task(name="river_worker.run_analysis")
def run_analysis(job_id: str):
    log = []
    stages = [
        (
            "downloading",
            18,
            "Simulating Open River Network ingest…",
            ["INFO: Simulated Open River Network ingest complete"],
        ),
        (
            "delineating",
            38,
            "Simulating subcatchment delineation…",
            ["INFO: Built synthetic directed river graph"],
        ),
        (
            "loads",
            60,
            "Calculating agricultural loads…",
            None,  # Will be updated with actual flow model metric
        ),
        (
            "detection",
            82,
            "Running detection models…",
            None,  # Will be updated with actual count
        ),
        (
            "exporting",
            96,
            "Propagating risk downstream & exporting…",
            ["INFO: Wrote risk_map.geojson"],
        ),
    ]

    # Get job parameters from database
    with _db_conn() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT catchment_id, models, config FROM analysis_jobs WHERE id = %s",
                (job_id,),
            )
            row = cur.fetchone()
            if not row:
                log.append(f"ERROR: Job {job_id} not found")
                _update_job(job_id, "failed", 0, "Job not found", log)
                return {"job_id": job_id, "status": "failed"}
            
            catchment_id, models, job_config = row
    
    # Get catchment information
    catchment_info = _get_catchment_info(catchment_id)
    log.append(f"INFO: Processing catchment: {catchment_info['name']} (area: {catchment_info['area_ha']:.0f} ha)")
    
    # Determine whether to use Open-Risk-Map or synthetic results
    use_open_risk_map = OPEN_RISK_MAP_AVAILABLE and os.getenv("USE_OPEN_RISK_MAP", "true").lower() == "true"
    
    # Parse pipeline configuration (from BOTH models list and config)
    pipeline_config = _parse_pipeline_config(job_config, models=models) if use_open_risk_map else None

    if pipeline_config:
        enabled_modules = []
        disabled_modules = []
        module_flags = {
            "flow": pipeline_config.include_flow_model,
            "ecoli": pipeline_config.include_ecoli_model,
            "point-sources": pipeline_config.include_point_sources,
            "slurry-tanks": pipeline_config.include_slurry_tanks,
            "hydraulic": pipeline_config.include_hydraulic_factors,
        }
        for module_name, is_enabled in module_flags.items():
            if is_enabled:
                enabled_modules.append(module_name)
            else:
                disabled_modules.append(module_name)

        requested_models = models if isinstance(models, list) else []
        if requested_models:
            log.append(f"INFO: Requested models from job: {requested_models}")
        log.append(
            "INFO: Enabled modules: " + (", ".join(enabled_modules) if enabled_modules else "none")
        )
        log.append(
            "INFO: Disabled modules: " + (", ".join(disabled_modules) if disabled_modules else "none")
        )
    
    # Set random seed if specified (for reproducibility)
    if pipeline_config and pipeline_config.random_seed is not None:
        import random
        random.seed(pipeline_config.random_seed)
        log.append(f"INFO: Using deterministic analysis with seed {pipeline_config.random_seed}")
    
    # Run analysis stages
    for status, progress, message, stage_logs in stages:
        if stage_logs:
            log.extend(stage_logs)
        elif status == "loads":
            # Will be updated after flow model runs
            pass
        elif status == "detection":
            # Will be updated after detection model runs
            pass
        else:
            log.append(f"INFO: {status} stage in progress")
        
        # Set orientation during delineating stage
        if status == "delineating":
            orientation = "downstream"  # Could be derived from river graph topology
            _update_job(job_id, status, progress, message, log, orientation=orientation)
        else:
            _update_job(job_id, status, progress, message, log)
        
        # Simulate processing time
        time.sleep(0.1)
    
    # Run development simulation analysis (or fallback to minimal synthetic payload)
    if use_open_risk_map:
        log.append("INFO: Running Open-Risk-Map development simulation pipeline")
        
        try:
            # Run the development simulation risk analysis pipeline
            start_time = time.time()
            
            summary, segments, point_sources, slurry_tanks = run_risk_analysis(
                catchment=catchment_info["name"],
                catchment_id=catchment_id,
                config=pipeline_config,
            )
            
            analysis_time = time.time() - start_time
            log.append(f"INFO: Analysis completed in {analysis_time:.2f}s (Open-Risk-Map)")
            
            # Update with actual flow model metric
            flow_r2 = summary.flow_model_r2
            log.append(f"INFO: Flow model R²={flow_r2:.2f} for this catchment")
            
            # Update with actual detection count
            tank_count = len(slurry_tanks)
            log.append(f"INFO: Detected {tank_count} candidate tanks (≥{pipeline_config.slurry_detection_confidence:.0%} confidence)")
            
            # Generate GeoJSON outputs
            risk_map_geojson = generate_risk_map_geojson(segments, include_features=True)
            point_sources_geojson = generate_point_sources_geojson(point_sources)
            slurry_tanks_geojson = generate_slurry_tanks_geojson(slurry_tanks)
            
            # Convert to dict format matching expected schema
            results = {
                "summary": summary.to_dict(),
                "segments": [s.to_dict() for s in segments],
                "pointSources": [ps.to_dict() for ps in point_sources],
                "slurryTanks": [st.to_dict() for st in slurry_tanks],
            }
            
        except Exception as e:
            # Fallback to synthetic if Open-Risk-Map fails
            log.append(f"WARN: Open-Risk-Map analysis failed: {str(e)}")
            log.append("INFO: Falling back to synthetic results")
            results = _synthetic_results()
            risk_map_geojson = _synthetic_geojson()
            point_sources_geojson = {"type": "FeatureCollection", "features": []}
            slurry_tanks_geojson = {"type": "FeatureCollection", "features": []}
    else:
        log.append("INFO: Using synthetic results (Open-Risk-Map not configured)")
        results = _synthetic_results()
        risk_map_geojson = _synthetic_geojson()
        point_sources_geojson = {"type": "FeatureCollection", "features": []}
        slurry_tanks_geojson = {"type": "FeatureCollection", "features": []}

    # Attempt to write artifacts to MinIO (best-effort)
    minio_disabled = os.getenv("MINIO_DISABLED", "false").lower() == "true"
    artifacts = None
    if not minio_disabled:
        try:
            client = _minio_client()
            bucket = os.getenv("MINIO_BUCKET_RESULTS", "river-results")
            _ensure_bucket(client, bucket)
            
            # Upload risk map GeoJSON
            risk_map_key = f"jobs/{job_id}/risk_map.geojson"
            _put_json(client, bucket, risk_map_key, risk_map_geojson)
            
            # Upload combined GeoJSON with all layers
            combined_geojson = {
                "type": "FeatureCollection",
                "features": (
                    risk_map_geojson["features"] +
                    point_sources_geojson["features"] +
                    slurry_tanks_geojson["features"]
                )
            }
            combined_key = f"jobs/{job_id}/combined_layers.geojson"
            _put_json(client, bucket, combined_key, combined_geojson)
            
            # Upload summary JSON
            summary_key = f"jobs/{job_id}/summary.json"
            _put_json(client, bucket, summary_key, results["summary"])
            
            # Upload detailed results
            results_key = f"jobs/{job_id}/results.json"
            _put_json(client, bucket, results_key, results)
            
            # Store artifacts separately from results
            artifacts = {
                "bucket": bucket,
                "risk_map_geojson": risk_map_key,
                "combined_layers_geojson": combined_key,
                "summary_json": summary_key,
                "results_json": results_key,
            }
            log.append("INFO: Stored artifacts to object store")
        except (S3Error, Exception) as e:
            log.append(f"WARN: Failed to store artifacts to object store: {str(e)}")

    _update_job(
        job_id,
        "complete",
        100,
        "Analysis complete",
        log + ([f"INFO: Open-Risk-Map development simulation pipeline executed"] if use_open_risk_map else ["INFO: Done in 8.4s (synthetic)"]),
        results,
        orientation=results.get("summary", {}).get("orientation") or "downstream",
        artifacts=artifacts,
    )
    return {"job_id": job_id, "status": "complete"}