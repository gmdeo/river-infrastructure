"""
Data models for Open-Risk-Map flood risk analysis results.

⚠️ SIMULATION DEVELOPMENT MODELS ONLY

These models represent the output format expected by the River Intelligence API,
matching the database schema and API contract.

CRITICAL SIMULATION NOTES:
- These are placeholder data structures for development
- All data generated is synthetic, not from real sources
- No scientific validation or field measurements
- Not suitable for production use or decision making
- Coordinates are algorithmically generated, not real geographic data

For production integration with real Open-Risk-Map, see:
/docs/OPEN_RISK_MAP_STATUS.md
"""

from typing import List, Optional, Any
from dataclasses import dataclass, asdict
from datetime import datetime


@dataclass
class RiverSegment:
    """Represents a segment of the river network with risk analysis data."""
    
    seg_id: str
    river_name: Optional[str] = None
    length_m: float = 0.0
    mean_flow_m3s: float = 0.0
    river_type: str = "main_river"  # main_river, tributary, drain
    slope_mperm: float = 0.0
    risk_percent: float = 0.0
    risk_category: str = "low"  # low, moderate, high, extreme
    ecoli_gm_coliforms: Optional[float] = None
    agricultural_load_ha: float = 0.0
    upstream_cumulative_load_ha: float = 0.0
    has_point_source: bool = False
    has_slurry_tank: bool = False
    geometry: Optional[dict] = None  # GeoJSON LineString
    
    def to_dict(self) -> dict:
        """Convert to dictionary for JSON serialization."""
        result = asdict(self)
        if self.geometry is None:
            result["geometry"] = None
        return result


@dataclass
class PointSource:
    """Represents a point source of pollution (e.g., water treatment plant)."""
    
    id: str
    name: Optional[str] = None
    type: str = "other"  # wtp_pipes, csos, other
    river_seg_id: Optional[str] = None
    discharge_m3day: Optional[float] = None
    ecoli_conc: Optional[float] = None
    geometry: Optional[dict] = None  # GeoJSON Point
    
    def to_dict(self) -> dict:
        """Convert to dictionary for JSON serialization."""
        result = asdict(self)
        if self.geometry is None:
            result["geometry"] = None
        return result


@dataclass
class SlurryTank:
    """Represents an agricultural slurry storage tank detected by analysis."""
    
    id: str
    river_seg_id: Optional[str] = None
    confidence: float = 0.0  # Detection confidence 0-1
    distance_to_river_m: float = 0.0
    capacity_m3: Optional[float] = None
    geometry: Optional[dict] = None  # GeoJSON Point/Polygon
    
    def to_dict(self) -> dict:
        """Convert to dictionary for JSON serialization."""
        result = asdict(self)
        if self.geometry is None:
            result["geometry"] = None
        return result


@dataclass
class RiskSummary:
    """Summary statistics and metadata for flood risk analysis."""
    
    catchment: str
    area_ha: float
    segments_analyzed: int
    max_risk_percent: float
    avg_risk_percent: float
    hotspot_count: int  # Number of segments with risk > 100%
    total_point_sources: int
    avg_flow: float  # Mean average flow across segments (m3/s)
    ecoli_grade: str  # A, B, C, D, E based on E.coli concentrations
    flow_model_r2: float  # R² score of flow model fit
    analysis_duration_s: Optional[float] = None
    timestamp: Optional[str] = None
    
    def to_dict(self) -> dict:
        """Convert to dictionary for JSON serialization."""
        result = asdict(self)
        if self.timestamp is None:
            result["timestamp"] = datetime.utcnow().isoformat() + "Z"
        return result