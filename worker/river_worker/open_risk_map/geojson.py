"""
GeoJSON generation utilities for Open-Risk-Map results.

⚠️ SIMULATION GEOMETRY GENERATION ONLY

This module provides functions to convert analysis results to GeoJSON format
suitable for visualization and export.

CRITICAL SIMULATION NOTES:
- All coordinates are ALGORITHMICALLY GENERATED, not from real geographic data
- No actual GIS integration or real-world referencing
- Synthetic geometries for development and testing only
- Not suitable for production mapping or GIS applications
- No spatial accuracy or real-world alignment

For production integration with real GIS data, see:
/docs/OPEN_RISK_MAP_STATUS.md
"""

import math
import random
from typing import List, Dict, Any, Optional

from .models import RiverSegment, PointSource, SlurryTank


def generate_risk_map_geojson(
    segments: List[RiverSegment],
    include_features: bool = True,
) -> Dict[str, Any]:
    """
    Generate GeoJSON FeatureCollection for the risk map.
    
    Args:
        segments: List of RiverSegment objects with computed risk values
        include_features: Whether to include feature geometries
                         (if False, returns empty features list for placeholder)
    
    Returns:
        GeoJSON FeatureCollection dictionary
    """
    if not include_features:
        return {"type": "FeatureCollection", "features": []}
    
    features = []
    
    for segment in segments:
        # Generate linestring geometry for the segment
        geometry = _generate_segment_geometry(segment)
        
        # Determine risk color for styling
        color = _get_risk_color(segment.risk_category)
        
        feature = {
            "type": "Feature",
            "id": segment.seg_id,
            "geometry": geometry,
            "properties": {
                "seg_id": segment.seg_id,
                "river_name": segment.river_name,
                "length_m": segment.length_m,
                "mean_flow_m3s": segment.mean_flow_m3s,
                "river_type": segment.river_type,
                "slope_mperm": segment.slope_mperm,
                "risk_percent": round(segment.risk_percent, 1),
                "risk_category": segment.risk_category,
                "ecoli_gm_coliforms": (
                    round(segment.ecoli_gm_coliforms, 0)
                    if segment.ecoli_gm_coliforms
                    else None
                ),
                "agricultural_load_ha": round(segment.agricultural_load_ha, 1),
                "upstream_cumulative_load_ha": round(segment.upstream_cumulative_load_ha, 1),
                "has_point_source": segment.has_point_source,
                "has_slurry_tank": segment.has_slurry_tank,
                "color": color,
            },
        }
        features.append(feature)
    
    return {
        "type": "FeatureCollection",
        "features": features,
    }


def generate_point_sources_geojson(point_sources: List[PointSource]) -> Dict[str, Any]:
    """
    Generate GeoJSON FeatureCollection for point sources.
    
    Args:
        point_sources: List of PointSource objects
    
    Returns:
        GeoJSON FeatureCollection dictionary
    """
    features = []
    
    for ps in point_sources:
        # Generate point geometry
        geometry = _generate_point_geometry(ps)
        
        # Color based on type
        type_colors = {
            "wtp_pipes": "#FF0000",  # Red for WTP
            "csos": "#FF6600",  # Orange for CSOs
            "other": "#333333",  # Gray for others
        }
        color = type_colors.get(ps.type, "#333333")
        
        feature = {
            "type": "Feature",
            "id": ps.id,
            "geometry": geometry,
            "properties": {
                "id": ps.id,
                "name": ps.name,
                "type": ps.type,
                "river_seg_id": ps.river_seg_id,
                "discharge_m3day": (
                    round(ps.discharge_m3day, 1) if ps.discharge_m3day else None
                ),
                "ecoli_conc": (
                    round(ps.ecoli_conc, 0) if ps.ecoli_conc else None
                ),
                "color": color,
            },
        }
        features.append(feature)
    
    return {
        "type": "FeatureCollection",
        "features": features,
    }


def generate_slurry_tanks_geojson(slurry_tanks: List[SlurryTank]) -> Dict[str, Any]:
    """
    Generate GeoJSON FeatureCollection for slurry tanks.
    
    Args:
        slurry_tanks: List of SlurryTank objects
    
    Returns:
        GeoJSON FeatureCollection dictionary
    """
    features = []
    
    for tank in slurry_tanks:
        # Generate point geometry
        geometry = _generate_point_geometry(tank)
        
        # Color based on confidence
        if tank.confidence >= 0.9:
            color = "#FF0000"  # Red - high confidence
        elif tank.confidence >= 0.8:
            color = "#FF6600"  # Orange - medium-high confidence
        else:
            color = "#FFFF00"  # Yellow - medium confidence
        
        feature = {
            "type": "Feature",
            "id": tank.id,
            "geometry": geometry,
            "properties": {
                "id": tank.id,
                "river_seg_id": tank.river_seg_id,
                "confidence": round(tank.confidence, 3),
                "distance_to_river_m": round(tank.distance_to_river_m, 1),
                "capacity_m3": (
                    round(tank.capacity_m3, 0) if tank.capacity_m3 else None
                ),
                "color": color,
            },
        }
        features.append(feature)
    
    return {
        "type": "FeatureCollection",
        "features": features,
    }


def _generate_segment_geometry(segment: RiverSegment) -> Optional[List[List[float]]]:
    """
    Generate an algorithmic LineString geometry for a simulated river segment.

    DEVELOPMENT SIMULATION NOTE:
    - Coordinates are deterministically synthesized from segment identifiers
    - Output is for UI/testing visualization only
    - This is NOT derived from real GIS river geometry data

    Returns:
        GeoJSON LineString coordinates (list of [lon, lat] pairs) or None
    """
    # Use segment properties to generate reasonable coordinates
    # This is a simplified implementation
    
    # Generate a starting point (based on segment ID hash)
    seed = hash(segment.seg_id)
    random.seed(seed)
    
    # Base coordinates (UK-centric)
    base_lon = -2.0 + (seed % 1000) / 10000.0  # -2.0 to -1.9
    base_lat = 51.0 + (seed % 1000) / 10000.0  # 51.0 to 51.1
    
    # Length in degrees (very rough approximation)
    length_deg = segment.length_m / 110000.0  # 1 degree ≈ 110 km at equator
    
    # Direction (varies by river type and position)
    direction = (seed % 360)  # 0-360 degrees
    
    # Convert to radians
    direction_rad = math.radians(direction)
    
    # Number of points in the line
    num_points = max(5, int(segment.length_m / 100))  # One point per 100m
    
    coords = [[base_lon, base_lat]]
    
    for i in range(1, num_points):
        # Move along the segment direction
        fraction = i / num_points
        
        # Add some meander
        meander = math.sin(fraction * math.pi * 2) * 0.001
        
        new_lon = base_lon + length_deg * fraction * math.cos(direction_rad) + meander
        new_lat = base_lat + length_deg * fraction * math.sin(direction_rad)
        
        coords.append([round(new_lon, 5), round(new_lat, 5)])
    
    # Reset random seed
    random.seed()
    
    return coords


def _generate_point_geometry(obj: Any) -> Optional[List[float]]:
    """
    Generate a point geometry for any object.
    
    Returns:
        GeoJSON Point coordinates or None
    """
    # Generate coordinates based on object ID
    seed = 0
    if isinstance(obj, RiverSegment):
        seed = hash(obj.seg_id) + 1000
    elif isinstance(obj, PointSource):
        seed = hash(obj.id) + 2000
    elif isinstance(obj, SlurryTank):
        seed = hash(obj.id) + 3000
    else:
        return None
    
    random.seed(seed)
    
    # Base coordinates (UK-centric)
    lon = -2.0 + (seed % 1000) / 10000.0
    lat = 51.0 + (seed % 1000) / 10000.0
    
    # Random.seed()
    
    return [round(lon, 5), round(lat, 5)]


def _get_risk_color(risk_category: str) -> str:
    """
    Get color code for a risk category.
    
    Args:
        risk_category: Risk category ("low", "moderate", "high", "extreme")
    
    Returns:
        Hex color code
    """
    colors = {
        "low": "#00FF00",  # Green
        "moderate": "#FFFF00",  # Yellow
        "high": "#FF9900",  # Orange
        "extreme": "#FF0000",  # Red
    }
    return colors.get(risk_category, "#999999")  # Default to gray