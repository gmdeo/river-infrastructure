from river_worker.app import _model_opt_in_toggles


def test_detection_alias_maps_to_slurry_toggle():
    toggles = _model_opt_in_toggles(["detection"])
    assert toggles is not None
    assert toggles["include_slurry_tanks"] is True
    assert toggles["include_point_sources"] is False
    assert toggles["include_flow_model"] is False
    assert toggles["include_ecoli_model"] is False


def test_detection_hydraulic_enables_flow_dependency():
    toggles = _model_opt_in_toggles(["detection", "hydraulic"])
    assert toggles is not None
    assert toggles["include_slurry_tanks"] is True
    assert toggles["include_hydraulic_factors"] is True
    assert toggles["include_flow_model"] is True
