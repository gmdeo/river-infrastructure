# Open-Risk-Map Development Implementation

## ⚠️ IMPORTANT DISCLAIMER

**This is a DEVELOPMENT SIMULATION implementation.** It provides realistic synthetic data for testing and development purposes only. It does **NOT** provide real hydrological computations or scientifically validated risk analysis.

For production use, integrate with the real Open-Risk-Map package at `/home/mm/river-models/Open-Risk-Map/`.

See `OPEN_RISK_MAP_STATUS.md` for complete status, limitations, and upgrade path.

---

## Overview

This development implementation provides a simplified simulation of flood risk analysis capabilities for the River Intelligence system. It generates realistic synthetic data to support development, testing, and prototyping of the River Intelligence architecture and user interfaces.

## Architecture

### Component Structure

```
worker/river_worker/
├── app.py                          # Main Celery worker (updated)
└── open_risk_map/                  # Development simulation package
    ├── __init__.py                 # Package exports
    ├── models.py                   # Data models (RiskSummary, RiverSegment, etc.)
    ├── pipeline.py                 # Simplified analysis pipeline (SIMULATION)
    └── geojson.py                  # GeoJSON generation utilities (ALGORITHMIC)
```

### Key Components

#### 1. Data Models (`models.py`)

Data models matching the expected API contract for future integration:
- **RiverSegment**: Represents river network segments with simulated analysis data
- **PointSource**: Represents synthetic pollution point sources (WTPs, CSOs, industrial)
- **SlurryTank**: Represents synthetically detected agricultural slurry storage tanks
- **RiskSummary**: Summary statistics from simulation (NO VALIDATION)

#### 2. Analysis Pipeline (`pipeline.py`)

**SIMULATION IMPLEMENTATION** - Not production-grade:
- **RiskAnalysisPipeline**: Simplified pipeline using empirical approximations
- **PipelineConfig**: Configuration parameters for simulation behavior
- **run_risk_analysis()**: Entry point for running simulation

Pipeline stages (all SIMULATED):
1. River network construction (generative, not real data)
2. Flow modeling (simplified Manning's approximation)
3. Point source processing (statistical distribution)
4. Slurry tank detection (confidence-based model)
5. Agricultural load propagation (simplified)
6. Risk score computation (parameter-based, not validated)

#### 3. GeoJSON Generation (`geojson.py`)

Algorithmic geometry generation for visualization:
- **generate_risk_map_geojson()**: Creates simulated risk map visualization
- **generate_point_sources_geojson()**: Creates synthetic point source layer
- **generate_slurry_tanks_geojson()**: Creates simulated slurry tank layer

## Configuration

### Pipeline Configuration

The simulation pipeline accepts configuration via the job `config` parameter:

```json
{
  "includePointSources": true,
  "includeSlurryTanks": true,
  "includeFlowModel": true,
  "includeEcoliModel": true,
  "includeHydraulicFactors": true,
  "lowRiskThreshold": 50.0,
  "moderateRiskThreshold": 100.0,
  "highRiskThreshold": 150.0,
  "slurryDetectionConfidence": 0.75,
  "randomSeed": null
}
```

Worker model-combination behavior:
- Worker derives pipeline toggles from BOTH `analysis_jobs.models` and `config`.
- Model names are case-insensitive and hyphen/underscore tolerant.
- Supported model names:
  - risk-map (backward-compatible umbrella alias: enables all modules)
  - flow / flow-model
  - ecoli / e-coli / ecoli-model
  - point-sources / point_sources / point-source-model
  - slurry / slurry-tanks / tank-detection
  - hydraulic / hydraulic-model
- If `models` is empty, malformed, or contains only unknown names: worker uses backward-compatible config/default behavior.
- If `models` is non-empty with recognized names: model modules are opt-in from `models` (still respecting config booleans if explicitly disabled).
- Dependency rule: enabling hydraulic model also enables flow model.

Combination examples:

```json
{
  "models": ["flow", "ecoli"],
  "config": {
    "randomSeed": 42
  }
}
```

```json
{
  "models": ["point-sources", "slurry"],
  "config": {
    "includeFlowModel": false,
    "includeHydraulicFactors": false,
    "randomSeed": 42
  }
}
```

```json
{
  "models": ["flow", "hydraulic", "point-sources", "slurry", "ecoli"],
  "config": {
    "randomSeed": 42
  }
}
```

**Note:** These are simulation parameters with no scientific validation.

### Environment Variables

- `USE_OPEN_RISK_MAP`: Set to "true" to enable simulation (default: true)
- `OPEN_RISK_MAP_FALLBACK_TO_SYNTHETIC`: Maintained for compatibility

## Methodology (Simulation)

### Simplified Flow Modeling

Uses simplified Manning's equation approximation for stochastic flow estimation:

```
Q ≈ base_flow * slope_factor * roughness_factor * type_factor * noise

Where:
- Q = simulated flow rate (m³/s)
- base_flow = function of agricultural area
- slope_factor ~ slope^0.3
- roughness_factor = (0.035 / n)^0.5
- noise = Gaussian variation based on model quality
```

**WARNING:** This is a simplification for development, not the validated Manning's equation used in production.

### Agricultural Load Calculation

**SIMULATION ONLY:**
- Estimates contributory agricultural land per segment
- Propagates loads downstream through simplified network
- Accounts for both local and upstream contributions

**LIMITATIONS:** Does not use real land use data, soil types, or agricultural practices.

### Risk Scoring

**UNVALIDATED PARAMETERS:** Risk score uses arbitrary weighted sum:

- Agricultural load intensity (40% - arbitrarily chosen)
- Point source proximity and magnitude (25% - arbitrarily chosen)
- Slurry tank risk (15% - arbitrarily chosen)
- Channel hydraulics - slope (10% - arbitrarily chosen)
- Concentration factor - flow dilution (10% - arbitrarily chosen)

Risk categories (SIMULATED):
- **Low**: < 50%
- **Moderate**: 50-100%
- **High**: 100-150%
- **Extreme**: > 150%

**CRITICAL:** These categories and weights are placeholders and not based on scientific validation.

### Slurry Tank Detection

**SIMULATION MODEL:** Uses confidence-based detection modeling:
- Confidence score generation based on segment characteristics
- Distance-based filtering to river network
- Risk-based prioritization and selection

**LIMITATIONS:** Does NOT use satellite imagery analysis or actual detection models.

## Implementation Notes

### Deterministic vs. Stochastic

The pipeline can run in stochastic (random) or deterministic (reproducible) mode:

```json
{
  "randomSeed": null  // Stochastic (default)
}
```

```json
{
  "randomSeed": 42  // Deterministic (reproducible)
}
```

### River Network Generation

**SIMULATION:** The pipeline generates hierarchical river networks with:
- Main channel segments (~60% of total)
- Tributary branches (~40% of total)
- Realistic topology and connectivity

**CRITICAL:** In production, this would derive from actual Open River Network datasets. Current implementation is generative and not based on real geographic data.

### GeoJSON Generation

**ALGORITHMIC:** GeoJSON geometries are generated algorithmically based on segment properties:
- River segments: LineString geometries with meander functions
- Point sources: Point geometries
- Slurry tanks: Point geometries

**LIMITATIONS:** These are simulated geometries, not real geographic coordinates.

## Known Limitations

### 1. No Real Data Sources
- All data is synthetically generated
- No connection to Environmental Agency databases
- No use of Open River Network, CROME land use, or other real datasets
- No temporal or spatial accuracy

### 2. No Scientific Validation
- Risk formulas are not scientifically validated
- Manning's equation is simplified, not exact
- Risk scoring weights are arbitrarily chosen
- No comparison with observed environmental data

### 3. No Regulatory Compliance
- Does not meet UKTAG standards
- Not suitable for Environment Agency reporting
- Cannot be used for regulatory compliance
- No alignment with WFD classification

### 4. No Production Readiness
- No performance optimization
- No robust error handling
- No data validation or sanitization
- No security controls for environmental data

### 5. Misleading Comments
Code contains comments that acknowledge limitations but present as production:
```python
# Line 127 in pipeline.py: "For implementation purposes..."
# Line 133: "In production, this would derive from real data"
# These should be updated to explicitly state "SIMULATION"
```

## Testing

### Running Tests

```bash
cd /home/mm/river-intelligence/worker
pytest tests/ -v
```

### Integration Tests

The worker includes integration tests verifying:
- Analysis task execution
- Result format compliance
- Artifact storage
- Error handling

**Note:** Tests validate code correctness, not scientific accuracy.

## Performance

Typical analysis duration (SIMULATION):
- Small catchments (< 10k ha): 1-3 seconds
- Medium catchments (10k-100k ha): 3-10 seconds
- Large catchments (> 100k ha): 10-30 seconds

Performance scales linearly with number of segments (SIMULATED networks).

## Data Flow

```
API Gateway -> Analysis Job -> Celery Queue -> Worker Simulation Pipeline
                                                    │
                                                    ├─ Simulated River Network Processing
                                                    ├─ Simplified Flow Modeling
                                                    ├─ Statistical Point Source Processing
                                                    ├─ Confidence-based Tank Detection
                                                    ├─ Simplified Load Propagation
                                                    └─ Parameter-based Risk Computation
                                                    │
                                         Results -> Database + MinIO
                                                    │
                                         API Gateway -> Client
```

## Extension Points

### Adding New Development Features

To extend the simulation for development purposes:

1. Add new model classes in `models.py`
2. Extend RiskAnalysisPipeline in `pipeline.py`
3. Update GeoJSON generation in `geojson.py`
4. Add configuration parameters in PipelineConfig

### Custom Risk Models (Development Only)

To implement custom simulation models:
1. Override `_compute_risk_scores()` method
2. Add custom risk factors
3. Adjust weighting coefficients (remember: NOT validated)

## Troubleshooting

### Simulation Not Available

If Open-Risk-Map module fails to import, the worker automatically falls back to synthetic results. Check:

1. All files in `open_risk_map/` directory exist
2. Python can import the module
3. Dependencies are installed

### Slow Analysis

If analysis is slow:
1. Check catchment size (larger = slower in simulation)
2. Review pipeline configuration
3. Consider limiting segment count
4. Use deterministic mode for reproducibility

### Memory Issues

For very large simulated catchments:
1. Reduce segment density
2. Process in batches
3. Enable disk-based intermediate storage

## Production Integration Path

### Real Open-Risk-Map Features

The production Open-Risk-Map package provides:
- **Real Data Sources:** 8+ environmental datasets
- **Validated Models:** Scientifically tested hydrological computations
- **Regulatory Standards:** UKTAG WFD alignment
- **Benchmarked Results:** Independent validation by WRc and ADAS

### Documentation

For complete information on upgrading to production:
- See `OPEN_RISK_MAP_STATUS.md` for detailed upgrade path
- Review `/home/mm/river-models/Open-Risk-Map/README.md` for real package documentation
- Follow the "Phase 3: Real Open-Risk-Map Integration" section in STATUS document

### Steps to Production

1. **Install Real Package:**
   ```bash
   cd /home/mm/river-models/Open-Risk-Map
   pip install -r requirements.txt
   python get_and_transform_data.py
   ```

2. **Create Integration Layer:**
   - Develop API wrapper around `RiskMap` class
   - Implement data transformation between schemas
   - Add configuration for real data paths

3. **Validate Outputs:**
   - Run on test catchments with known results
   - Compare simulation outputs with real data
   - Validate API contract compliance

4. **Deploy with Controls:**
   - Implement proper error handling
   - Add monitoring and alerting
   - Train users on production system
   - Maintain simulation as fallback for testing

## References

### Development Implementation
- This code: Development simulation for River Intelligence
- Purpose: Testing, prototyping, UI/UX development
- Status: NOT production ready

### Production Reference
- Real Open-Risk-Map: `/home/mm/river-models/Open-Risk-Map/`
- Scientific basis: Validated hydrological models
- Regulatory alignment: UKTAG WFD standards

### Standard Documentation
- Manning's equation: Standard hydraulics textbook
- UK water quality standards: Environment Agency guidelines
- E. coli classification: WHO guidelines
- Agricultural best practices: DEFRA recommendations

**Note:** References are for context only. Current implementation does not fully implement these standards.

## Contact

For questions or issues:
- Development simulation: This implementation
- Production Open-Risk-Map: See `/home/mm/river-models/Open-Risk-Map/`
- Project documentation: See `OPEN_RISK_MAP_STATUS.md`

---

**⚠️ REMEMBER: This is a SIMULATION implementation. See `OPEN_RISK_MAP_STATUS.md` for complete limitations and upgrade path.**