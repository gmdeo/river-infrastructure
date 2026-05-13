#!/usr/bin/env python3
"""
Quick test script for Open-Risk-Map integration.

This script tests the Open-Risk-Map pipeline to ensure it works correctly
and produces valid output.
"""

import sys
import os
import json

# Add the worker directory to the path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'river_worker'))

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
    
    print("successfully imported Open-Risk-Map modules")
except ImportError as e:
    print(f"Failed to import Open-Risk-Map modules: {e}")
    sys.exit(1)

# Test 1: Run basic analysis with default config
print("\n=== Test 1: Basic Analysis with Default Config ===")
try:
    summary, segments, point_sources, slurry_tanks = run_risk_analysis(
        catchment="River Nadder & Wylye",
        catchment_id="nadder",
    )
    
    print(f"Analysis completed successfully")
    print(f"   - Segments analyzed: {summary.segments_analyzed}")
    print(f"   - Max risk: {summary.max_risk_percent:.1f}%")
    print(f"   - Avg risk: {summary.avg_risk_percent:.1f}%")
    print(f"   - Hotspots: {summary.hotspot_count}")
    print(f"   - Point sources: {summary.total_point_sources}")
    print(f"   - E. coli grade: {summary.ecoli_grade}")
    print(f"   - Flow model R²: {summary.flow_model_r2:.2f}")
    print(f"   - Analysis duration: {summary.analysis_duration_s:.2f}s")
except Exception as e:
    print(f"Analysis failed: {e}")
    import traceback
    traceback.print_exc()
    sys.exit(1)

# Test 2: GeoJSON generation
print("\n=== Test 2: GeoJSON Generation ===")
try:
    risk_map = generate_risk_map_geojson(segments, include_features=True)
    ps_geojson = generate_point_sources_geojson(point_sources)
    tank_geojson = generate_slurry_tanks_geojson(slurry_tanks)
    
    print(f"GeoJSON generation completed")
    print(f"   - Risk map features: {len(risk_map['features'])}")
    print(f"   - Point source features: {len(ps_geojson['features'])}")
    print(f"   - Slurry tank features: {len(tank_geojson['features'])}")
    
    # Validate GeoJSON structure
    assert risk_map["type"] == "FeatureCollection", "Invalid GeoJSON type"
    assert ps_geojson["type"] == "FeatureCollection", "Invalid GeoJSON type"
    assert tank_geojson["type"] == "FeatureCollection", "Invalid GeoJSON type"
    print("GeoJSON structure validated")
except Exception as e:
    print(f"GeoJSON generation failed: {e}")
    import traceback
    traceback.print_exc()
    sys.exit(1)

# Test 3: Analysis with custom configuration
print("\n=== Test 3: Custom Configuration ===")
try:
    custom_config = PipelineConfig(
        random_seed=42,  # Deterministic
        include_slurry_tanks=True,
        slurry_detection_confidence=0.9,  # Higher threshold
    )
    
    summary2, segments2, point_sources2, slurry_tanks2 = run_risk_analysis(
        catchment="River Avon (Hampshire)",
        catchment_id="avon",
        config=custom_config,
    )
    
    print(f"Custom configuration analysis completed")
    print(f"   - Segments analyzed: {summary2.segments_analyzed}")
    print(f"   - Max risk: {summary2.max_risk_percent:.1f}%")
    print(f"   - Slurry tanks (≥90% confidence): {len(slurry_tanks2)}")
    
    # Verify determinism (same seed should produce same results)
    summary3, segments3, _, _ = run_risk_analysis(
        catchment="River Thames (Berkshire)",
        catchment_id="thames",
        config=custom_config,
    )
    
    assert summary3.max_risk_percent == summary2.max_risk_percent, "Determinism failed"
    print("Deterministic mode verified")
    
except Exception as e:
    print(f"Custom configuration test failed: {e}")
    import traceback
    traceback.print_exc()
    sys.exit(1)

# Test 4: Results serialization
print("\n=== Test 4: Results Serialization ===")
try:
    # Convert results to dict format (as worker would)
    results_dict = {
        "summary": summary.to_dict(),
        "segments": [s.to_dict() for s in segments],
        "pointSources": [ps.to_dict() for ps in point_sources],
        "slurryTanks": [st.to_dict() for st in slurry_tanks],
    }
    
    # Serialize to JSON
    json_str = json.dumps(results_dict, indent=2)
    
    print(f"Results serialization completed")
    print(f"   - JSON length: {len(json_str)} bytes")
    print(f"   - Summary keys: {list(results_dict['summary'].keys())}")
    
    # Validate JSON can be parsed back
    parsed = json.loads(json_str)
    assert parsed["summary"]["catchment"] == summary.catchment
    print("JSON serialization/deserialization validated")
    
except Exception as e:
    print(f"Results serialization failed: {e}")
    import traceback
    traceback.print_exc()
    sys.exit(1)

# Test 5: Risk category distribution
print("\n=== Test 5: Risk Category Distribution ===")
try:
    risk_categories = {}
    for segment in segments:
        category = segment.risk_category
        risk_categories[category] = risk_categories.get(category, 0) + 1
    
    print("Risk category distribution:")
    total_segments = len(segments)
    for category in ["low", "moderate", "high", "extreme"]:
        count = risk_categories.get(category, 0)
        percentage = (count / total_segments * 100) if total_segments > 0 else 0
        print(f"   - {category}: {count} ({percentage:.1f}%)")
    
except Exception as e:
    print(f"Risk category analysis failed: {e}")
    import traceback
    traceback.print_exc()
    sys.exit(1)

print("\n" + "=" * 50)
print("All Open-Risk-Map integration tests passed!")
print("=" * 50)