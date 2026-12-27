"""Deterministic checks. No cross-row estimation or filling."""
import numpy as np
import pandas as pd

from .schema import ROUTE, KEY

SPEED = "current_speed_kmh"
RAIN = "precipitation_mm"
WMO = {0, 1, 2, 3, 45, 48, 51, 53, 55, 56, 57, 61, 63, 65, 66, 67,
       71, 73, 75, 77, 80, 81, 82, 85, 86, 95, 96, 97, 99}
POLICY = "817c7c92ccc717bb9653c1e3eff703d7a26eef82e14932a7492ffba1e9febd3e"
METRICS = ["valid_speed", "valid_ci", "valid_weather", "valid_all_metrics"]
MASKS = {
    "valid_speed": ("Có tốc độ ≥ 0, đạt kiểm tra speed", "Mô tả tốc độ", "Không đảm bảo có CI"),
    "valid_ci": ("Có CI trong [0,1], đạt kiểm tra ci", "Mô tả CI", "Không dùng ci_raw thay thế"),
    "valid_weather": ("Có mưa và mã WMO, đạt kiểm tra weather", "Phân tích thời tiết", "Cửa sổ lặp"),
    "valid_all_metrics": ("Giao ba cờ valid trên", "Phân tích chung", "Có thể thiên lệch chọn mẫu"),
    "is_missed_slot": ("collector13_status = missed", "Kiểm lịch", "Vẫn có khóa"),
    "is_partial_slot": ("collector13_status = partial", "Kiểm tra tài nguyên", "Có thể còn phép đo"),
    "is_domain_violation": ("Ít nhất một quy tắc thất bại", "Rà soát", "Không loại cả dòng"),
}


def evaluate(raw, x, routes, status):
    failures, definitions = {}, []
    missed = status.eq("missed")
    codes = raw.quality_reason_codes

    def rule(group, field, formula, passed):
        name = f"{group}.{field}"
        failures[name] = ~passed.fillna(False).astype(bool)
        definitions.append(dict(rule=name, condition=formula))

    for field, group in [(SPEED, "speed"), ("ci", "ci"), ("ci_raw", "raw"), (RAIN, "weather")]:
        value = x[field]
        bounded = field in {"ci", "ci_raw"}
        rule(group, field, "[0,1]" if bounded else "≥ 0",
             value.isna() | (value.between(0, 1) if bounded else value.ge(0)))
    for field in x:
        if field.endswith("_coverage"):
            group = {"target_valid_coverage": "ci", "absolute_speed_coverage": "speed"}.get(field, "qc")
            rule(group, field, "[0,1] ± 1e-9", x[field].isna() | x[field].between(-1e-9, 1+1e-9))
    for metric, group, coverage, code in [
        ("ci", "ci", "target_valid_coverage", "TARGET_COVERAGE_LOW"),
        (SPEED, "speed", "absolute_speed_coverage", "ABSOLUTE_SPEED_COVERAGE_LOW")
    ]:
        rule(group, "publication", "Có giá trị ⇒ coverage + 1e-9 ≥ 0.95, không mã thiếu phủ, không missed",
             x[metric].isna() | (~missed & (x[coverage] + 1e-9 >= .95) & ~codes.str.contains(code)))
        rule("qc", coverage + "_present", "Có độ phủ khi có phiên", x[coverage].isna() == missed)
    rule("ci", "raw_match", "CI công bố bằng ci_raw", x.ci.isna() | x.ci.eq(x.ci_raw))
    rule("ci", "ready", "ci_ready và ci_status valid khớp CI",
         x.ci_ready.eq(x.ci.notna()) & raw.ci_status.eq("valid").eq(x.ci.notna()))
    rule("qc", "technical_status", "missed / passed khi có CI / incomplete",
         raw.technical_status.eq(np.where(missed, "missed", np.where(x.ci.notna(), "passed", "incomplete"))))
    required = [RAIN, "weather_code", "road_type", "lanes_mean", "junction_count", "signal_count"]
    ready = x.ci.notna() & x[required].notna().all(axis=1) & ~codes.str.contains("COVARIATE_CONFLICT")
    rule("qc", "model_ready", "CI + " + ", ".join(required) + " và không COVARIATE_CONFLICT",
         x.model_ready.eq(ready) & raw.model_status.eq(np.where(
             ready, "ready", np.where(x.ci.isna(), "target_unavailable", "missing_covariates"))))
    rule("qc", "needs_review", "Có mã lý do", x.needs_review.eq(codes.ne("")))
    rule("qc", "structural", "Không có freeflow và paired coverage",
         x.freeflow_speed_kmh.isna() & x.paired_speed_coverage.isna())

    has_weather = x[RAIN].notna() | x.weather_code.notna()
    rule("weather", "pair", "Có cả hai trường hoặc cùng thiếu", x[RAIN].isna() == x.weather_code.isna())
    rule("weather", "weather_code", f"WMO ∈ {sorted(WMO)}", x.weather_code.isna() | x.weather_code.isin(WMO))
    rule("weather", "alignment", "Khi công bố, gap ∈ [-60,900] s, lưới 0–5000 m, không missed",
         ~has_weather | (~missed & x.weather_gap_s.between(-60, 900)
                         & x.weather_grid_distance_m.between(0, 5000)
                         & ~codes.str.contains("WEATHER_MISSING|WEATHER_STALE|WEATHER_GRID_FAR")))
    gap = (x.scheduled_at - x.weather_valid_at).dt.total_seconds()
    duration = (x.precipitation_window_end - x.precipitation_window_start).dt.total_seconds()
    rule("weather", "window", "Khi công bố, end = valid_at, end − start = interval > 0, lịch − end = gap (s)",
         ~has_weather | (duration.gt(0) & duration.eq(x.precipitation_interval_seconds)
                         & x.precipitation_window_end.eq(x.weather_valid_at) & gap.eq(x.weather_gap_s)))

    for field in routes.columns.drop(ROUTE):
        rule("registry", field, "Trùng routes.csv theo mã hướng",
             raw[field].eq(raw[ROUTE].map(routes.set_index(ROUTE)[field])))
    rule("static", "length", "Chiều dài dương và khớp trong sai số tương đối 1e-9",
         x.length_m.gt(0) & x.segment_length_m.gt(0)
         & (x.length_m-x.segment_length_m).abs().le(1e-9*x.segment_length_m))
    rule("static", "lanes", "0 < min ≤ hai trung bình ≤ max (sai số 1e-9)",
         x.lanes_min.gt(0) & x.lanes_mean.between(x.lanes_min-1e-9, x.lanes_max+1e-9)
         & x.lanes_known_only_mean.between(x.lanes_min-1e-9, x.lanes_max+1e-9))
    for k in ("signal", "junction"):
        rule("static", k, "Số đếm và số đã biết không âm",
             x[k+"_count"].ge(0) & x[k+"_known_count"].ge(0))
    constants = dict(study_id="hcm_urban_13paths", registry_version="main13_20261117_869a0f5a",
                     schema_version="2.0-relative-ci", graph_version="09763400d0887076fc48",
                     source_contract_version="orbis_relative_ci_contract_v2", scientific_release="false",
                     collection_kind="scheduled", time_slot_kind="scheduled", reference_complete="true",
                     target_method="length_weighted_relative_speed_v1",
                     speed_method="harmonic_current_on_own_support_v1", speed_source_product="orbis_vector_flow_v2")
    for k, value in constants.items():
        rule("source", k, value, raw[k].eq(value))
    rule("source", "processing_policy_sha256", POLICY + " trừ missed",
         raw.processing_policy_sha256.eq(np.where(missed, "", POLICY)))
    rule("source", "ids", "Có run, snapshot ngoài missed, đúng mã hướng",
         raw.processing_run_id.ne("") & raw.source_snapshot_id.ne("").eq(~missed)
         & raw[ROUTE].eq(raw.segment_id + "__" + raw.direction_id))

    violations = pd.DataFrame(failures)
    masks = pd.DataFrame(index=x.index)
    for group, fields in [("speed", [SPEED]), ("ci", ["ci"]), ("weather", [RAIN, "weather_code"])]:
        masks["valid_"+group] = (x[fields].notna().all(axis=1)
                                 & ~violations.filter(regex="^"+group+r"\.").any(axis=1))
    masks["valid_all_metrics"] = masks.all(axis=1)
    masks["is_missed_slot"] = missed
    masks["is_partial_slot"] = status.eq("partial")
    masks["is_domain_violation"] = violations.any(axis=1)
    rules = pd.DataFrame(definitions)
    rules["violations"] = violations.sum().to_numpy()
    i, j = np.where(violations)
    details = raw.iloc[i][["observation_id", *KEY]].copy()
    details["rule"] = violations.columns[j]
    return masks, rules, details


def classify(raw, masks):
    """One explanation per metric, with all original co-occurring codes alongside."""
    result = raw[["observation_id", *KEY, "quality_reason_codes"]].copy()
    codes = raw.quality_reason_codes
    for metric, field, reason in [("ci", "ci", "TARGET_COVERAGE_LOW|RELATIVE_SPEED_CONFLICT"),
                                  ("speed", SPEED, "ABSOLUTE_SPEED_COVERAGE_LOW|ABSOLUTE_SPEED_CONFLICT"),
                                  ("weather", RAIN, "WEATHER_STALE|WEATHER_GRID_FAR|WEATHER_CODE_UNSUPPORTED")]:
        result[metric] = np.select([
            masks["valid_"+metric], masks.is_missed_slot,
            raw[field].ne("") | ((metric == "weather") & raw.weather_code.ne("")),
            (metric == "ci") & raw.ci_raw.ne(""),
            codes.str.contains(reason),
            (metric == "weather") & codes.str.contains("WEATHER_MISSING")
        ], ["valid", "missed", "invalid", "raw_withheld", "qc_block", "resource_or_input_missing"],
            default="unknown")
    return result
