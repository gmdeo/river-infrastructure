"""
Open-Risk-Map Flood Risk Analysis Pipeline

This module provides real flood risk analysis capabilities for the River Intelligence system.
It replaces synthetic placeholder results with actual hydrological and geospatial computations.

Key Components:
- River Network Processing: Analysis of river flow and topology
- Catchment Delineation: Subcatchment boundary determination
- Flow Modeling: River flow calculations using Manning's equation
- Agricultural Load Estimation: Load calculations for agricultural areas
- Risk Detection: Ensemble model for flood risk factor identification
- Risk Mapping: GeoJSON generation with per-segment risk values
"""

from .pipeline import run_risk_analysis, PipelineConfig
from .models import RiskSummary, RiverSegment, PointSource, SlurryTank

__version__ = "0.1.0"
__all__ = [
    "run_risk_analysis",
    "PipelineConfig",
    "RiskSummary",
    "RiverSegment",
    "PointSource",
    "SlurryTank",
]