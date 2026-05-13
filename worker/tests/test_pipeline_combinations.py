from river_worker.app import _parse_pipeline_config
from river_worker.open_risk_map import PipelineConfig, run_risk_analysis


def test_risk_map_alias_keeps_backward_compatible_full_stack_enabled():
    parsed = _parse_pipeline_config({}, models=["risk-map"])

    assert parsed.include_flow_model is True
    assert parsed.include_ecoli_model is True
    assert parsed.include_point_sources is True
    assert parsed.include_slurry_tanks is True
    assert parsed.include_hydraulic_factors is True


def test_unknown_models_fallback_to_backward_compatible_defaults():
    parsed = _parse_pipeline_config({}, models=["unknown-model"])

    assert parsed.include_flow_model is True
    assert parsed.include_ecoli_model is True
    assert parsed.include_point_sources is True
    assert parsed.include_slurry_tanks is True
    assert parsed.include_hydraulic_factors is True


def test_malformed_models_input_fallback_to_backward_compatible_defaults():
    parsed = _parse_pipeline_config({}, models="flow")

    assert parsed.include_flow_model is True
    assert parsed.include_ecoli_model is True
    assert parsed.include_point_sources is True
    assert parsed.include_slurry_tanks is True
    assert parsed.include_hydraulic_factors is True


def test_hydraulic_model_alias_enables_flow_dependency():
    parsed = _parse_pipeline_config({}, models=["hydraulic-model"])

    assert parsed.include_hydraulic_factors is True
    assert parsed.include_flow_model is True


def test_flow_disabled_sets_zero_flow_model_r2():
    parsed = _parse_pipeline_config({"randomSeed": 7}, models=["ecoli"])
    summary, _, _, _ = run_risk_analysis(
        catchment="River Nadder & Wylye",
        catchment_id="nadder",
        config=parsed,
    )

    assert summary.flow_model_r2 == 0.0


def test_ecoli_disabled_sets_na_and_segment_values_none():
    config = PipelineConfig(
        include_ecoli_model=False,
        random_seed=42,
    )

    summary, segments, _, _ = run_risk_analysis(
        catchment="River Nadder & Wylye",
        catchment_id="nadder",
        config=config,
    )

    assert summary.ecoli_grade == "NA"
    assert segments
    assert all(segment.ecoli_gm_coliforms is None for segment in segments)


def test_detection_disabled_returns_empty_outputs():
    config = PipelineConfig(
        include_point_sources=False,
        include_slurry_tanks=False,
        random_seed=42,
    )

    _, _, point_sources, slurry_tanks = run_risk_analysis(
        catchment="River Nadder & Wylye",
        catchment_id="nadder",
        config=config,
    )

    assert point_sources == []
    assert slurry_tanks == []


def test_model_name_mapping_and_opt_in_parsing():
    parsed = _parse_pipeline_config(
        {
            "includeFlowModel": True,
            "includePointSources": True,
            "includeSlurryTanks": True,
            "includeEcoliModel": True,
            "includeHydraulicFactors": True,
            "randomSeed": 123,
        },
        models=["Flow-Model", "E-Coli", "point_sources", "slurry-tanks", "Hydraulic-Model"],
    )

    assert parsed.include_flow_model is True
    assert parsed.include_ecoli_model is True
    assert parsed.include_point_sources is True
    assert parsed.include_slurry_tanks is True
    assert parsed.include_hydraulic_factors is True

    parsed_flow_only = _parse_pipeline_config({}, models=["flow"])
    assert parsed_flow_only.include_flow_model is True
    assert parsed_flow_only.include_ecoli_model is False
    assert parsed_flow_only.include_point_sources is False
    assert parsed_flow_only.include_slurry_tanks is False
    assert parsed_flow_only.include_hydraulic_factors is False


def test_combination_run_returns_schema_compatible_payload():
    config = PipelineConfig(
        include_flow_model=True,
        include_ecoli_model=True,
        include_point_sources=True,
        include_slurry_tanks=True,
        include_hydraulic_factors=True,
        random_seed=99,
    )

    summary, segments, point_sources, slurry_tanks = run_risk_analysis(
        catchment="River Nadder & Wylye",
        catchment_id="nadder",
        config=config,
    )

    results = {
        "summary": summary.to_dict(),
        "segments": [segment.to_dict() for segment in segments],
        "pointSources": [point_source.to_dict() for point_source in point_sources],
        "slurryTanks": [slurry_tank.to_dict() for slurry_tank in slurry_tanks],
    }

    assert set(results.keys()) == {"summary", "segments", "pointSources", "slurryTanks"}

    required_summary_fields = {
        "catchment",
        "area_ha",
        "segments_analyzed",
        "max_risk_percent",
        "avg_risk_percent",
        "hotspot_count",
        "total_point_sources",
        "avg_flow",
        "ecoli_grade",
        "flow_model_r2",
    }
    assert required_summary_fields.issubset(set(results["summary"].keys()))

    assert isinstance(results["segments"], list)
    assert len(results["segments"]) > 0
    assert isinstance(results["pointSources"], list)
    assert isinstance(results["slurryTanks"], list)
