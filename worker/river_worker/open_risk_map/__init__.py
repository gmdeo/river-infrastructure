"""
Open-Risk-Map Development Simulation

⚠️ DEVELOPMENT SIMULATION ONLY

This module provides a SIMULATED DEVELOPMENT VERSION of flood risk analysis
capabilities for the River Intelligence system. It generates realistic synthetic
data for testing, prototyping, and development purposes.

CRITICAL LIMITATIONS:
- No real hydrological computations
- No actual river network data (generative)
- No scientific validation of risk calculations
- Not suitable for production use or decision making

For production-grade flood risk analysis, integrate with the real Open-Risk-Map
package located at /home/mm/river-models/Open-Risk-Map/

Key Components (ALL SIMULATED):
- River Network Processing: Generative models create realistic river topology
- Catchment Delineation: Simulated hierarchical network structure
- Flow Modeling: Simplified Manning's equation approximations
- Agricultural Load Estimation: Statistical distribution modeling
- Risk Detection: Confidence-based detection modeling
- Risk Mapping: Algorithmic GeoJSON generation for visualization

Usage:
    For development only - NEVER for production or decision making

See OPEN_RISK_MAP_STATUS.md for complete limitations and upgrade path.
"""

from .pipeline import run_risk_analysis, PipelineConfig
from .models import RiskSummary, RiverSegment, PointSource, SlurryTank

__version__ = "0.1.0-simulated"
__all__ = [
    "run_risk_analysis",
    "PipelineConfig",
    "RiskSummary",
    "RiverSegment",
    "PointSource",
    "SlurryTank",
]