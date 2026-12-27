# Analytical data dictionary

research_full24_v1 · 10,656 keys · 12 directions × 24 days × 37 slots · 83 source fields + 7 masks. The original study and registry identifiers refer to the collector. They do not expand the analytical scope.

¹ Nullable describes blanks in this snapshot only. It does not guarantee future completeness. Keys and masks must be present. Empty code lists express no recorded reason. Never replace missing values with zero. Observed extrema are rounded to ten significant digits. Coverage tolerates floating point drift of 1e−9.

² A related mask guides analysis, without directly validating every listed field. A dash indicates no dedicated mask or no applicable value. valid_all_metrics requires all three metrics. Missed and partial flags describe the original 13-path slot. A technical pass does not imply independent calibration. Audit flags may reveal the target.

CI = Σ Lᵢ(1 − rᵢ) / Σ Lᵢ on disjoint eligible intervals. Zero indicates no relative speed loss. Speed uses its own support, Σ Lᵢ / Σ (Lᵢ / vᵢ), with zero speed handled separately. Publication requires at least 95% coverage per metric plus quality checks. No free-flow reconstruction.

ICT = UTC+7. A 900-second accumulation may occur in several five-minute slots. Deduplicate by location and window before totaling precipitation. Check actual availability before forecasting.

Observed codes describe this version only. WMO 0 clear, 1 mainly clear, 2 partly cloudy, 3 overcast, 51/53/55 light/moderate/dense drizzle, 80/81 slight/moderate rain showers, 95 slight or moderate thunderstorm.

valid = published, conflict = inconsistent inputs, missed = missed slot, missing_input = missing support. clear = no closure detected, unknown = unresolved. passed/incomplete refer to technical checks. ready, target_unavailable and missing_covariates refer to legacy ETL only.

primary/secondary/tertiary are OSM highway classes. mixed combines classes. mapped_signal/no_mapped_signal indicate mapped presence/absence. complete = complete record, osm_unverified = unverified OSM data, draft = pending review, not_evaluated = no calibration assessment, scheduled = planned collection.

MISSING_CAPTURE / PARTIAL_CAPTURE mark absent or partial capture. WEATHER_MISSING marks unavailable weather. SOURCE_SCHEMA_INVALID and TRAFFIC_TIME_MISALIGNED flag schema and timing issues. TARGET_COVERAGE_LOW / ABSOLUTE_SPEED_COVERAGE_LOW flag insufficient CI / speed support. RELATIVE_SPEED_CONFLICT / ABSOLUTE_SPEED_CONFLICT flag inconsistent speeds. RELATIVE_POLICY_RESOLVED records policy resolution.

Sources: analysis/phase1/dictionary.tsv, src/processing/target.py, analysis/phase2a/quality.py, Open-Meteo WMO table (https://open-meteo.com/en/docs).

## Phase 1B

| Field | Layer | Group | Type | Definition | Unit | Source | Grain | Domain or format | Observed codes or numeric range | Nullable¹ | Blanks | Meaning of blank | Related mask² | Derivation | Role |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| absolute_speed_coverage | 1B | quality | float | Length share with valid absolute speed | ratio | TomTom Orbis / ETL | Path × slot | [0, 1] | 0 … 1 | Yes | 12 | Missed slot | valid_speed | Supported length / path length | quality_flag_or_diagnostic |
| accepted_direction_coverage | 1B | quality | float | Length share accepted under source direction checks | ratio | TomTom Orbis / ETL | Path × slot | [0, 1] | 0 … 1 | Yes | 12 | Missed slot | — | Supported length / path length | quality_flag_or_diagnostic |
| calibration_status | 1B | quality | string | Field calibration status | — | Collector / ETL | Path × slot | Text | not_evaluated | No | 0 | — | — | ETL output | quality_flag_or_diagnostic |
| ci | 1B | traffic | float | Published congestion index after quality checks | ratio | TomTom Orbis / ETL | Path × slot | [0, 1] | 0 … 0.9 | Yes | 435 | Unavailable or withheld | valid_ci | Length-weighted mean of 1 − relative speed, gated | traffic |
| ci_policy_resolution_used | 1B | quality | bool | Whether the relative speed conflict policy was used | — | TomTom Orbis / ETL | Path × slot | true / false | false, true | No | 0 | — | valid_ci | ETL output | quality_flag_or_diagnostic |
| ci_raw | 1B | diagnostic | float | Pre-gate CI, potentially present even when published CI is suppressed | ratio | TomTom Orbis / ETL | Path × slot | [0, 1] | 0 … 0.925 | Yes | 26 | Unavailable or withheld | valid_ci | Before publication gates | diagnostic |
| ci_ready | 1B | quality | bool | Published CI is available | — | TomTom Orbis / ETL | Path × slot | true / false | false, true | No | 0 | — | valid_ci | ci ≠ null | quality_flag_or_diagnostic |
| ci_status | 1B | quality | string | CI publication outcome | — | TomTom Orbis / ETL | Path × slot | Text | conflict, missed, missing_input, valid | No | 0 | — | valid_ci | ETL output | quality_flag_or_diagnostic |
| closure_status | 1B | quality | string | Closure assessment across source intervals | — | TomTom Orbis / ETL | Path × slot | Text | clear, unknown | Yes | 12 | Missed slot | — | ETL output | quality_flag_or_diagnostic |
| collection_kind | 1B | provenance | string | Capture session category | — | Schedule | Slot | Text | scheduled | No | 0 | — | — | Recorded metadata | metadata |
| current_speed_kmh | 1B | traffic | float | Current speed over its own supported length | km/h | TomTom Orbis / ETL | Path × slot | ≥ 0 | 3 … 35 | Yes | 639 | Unavailable or withheld | valid_speed | Length-weighted harmonic mean | traffic |
| day_of_week | 1B | calendar | int | ISO weekday from Monday (1) to Sunday (7) | — | Schedule | Day | 1–7 | 1 … 7 | No | 0 | — | — | ISO(local_date) | calendar |
| day_type | 1B | calendar | string | Monday to Friday versus Saturday and Sunday | — | Schedule | Day | weekday / weekend | weekday, weekend | No | 0 | — | — | day_of_week ≥ 6 → weekend | categorical |
| direction_id | 1B | key | string | Registry orientation from A to B or in reverse | — | OSM / registry | Directed path | A_TO_B / B_TO_A | A_TO_B, B_TO_A | No | 0 | — | — | Static lookup | identifier |
| direction_label | 1B | static | string | Start and end coordinates in travel order, longitude then latitude | ° | OSM / registry | Directed path | (lon, lat) → (lon, lat) | — | No | 0 | — | — | Static lookup | categorical |
| direction_method | 1B | provenance | string | OpenLR direction matching rule | — | TomTom Orbis / ETL | Path × slot | Text | directed_openlr_occurrence_v2 | No | 0 | — | — | Recorded metadata | metadata |
| footprint_method | 1B | provenance | string | Geometry footprint matching rule | — | TomTom Orbis / ETL | Path × slot | Text | directed_component_consensus_v2 | Yes | 12 | Missed slot | — | Recorded metadata | metadata |
| freeflow_speed_kmh | 1B | traffic | float | Absolute free-flow speed, unavailable in this product | km/h | TomTom Orbis / ETL | Path × slot | ≥ 0 | None | Yes | 10656 | Unsupported | — | ETL output | traffic |
| geometry_association_coverage | 1B | quality | float | Length share associated with source geometry | ratio | TomTom Orbis / ETL | Path × slot | [0, 1] | 0 … 1 | Yes | 12 | Missed slot | — | Supported length / path length | quality_flag_or_diagnostic |
| geometry_coverage | 1B | quality | float | Length share covered under ETL geometry rules | ratio | TomTom Orbis / ETL | Path × slot | [0, 1] | 0 … 1 | Yes | 12 | Missed slot | — | Supported length / path length | quality_flag_or_diagnostic |
| geometry_present_coverage | 1B | quality | float | Length share with source geometry present | ratio | TomTom Orbis / ETL | Path × slot | [0, 1] | 0 … 1 | Yes | 12 | Missed slot | — | Supported length / path length | quality_flag_or_diagnostic |
| graph_version | 1B | provenance | string | Reference OSM graph version | — | OSM / registry | Directed path | Text | — | No | 0 | — | — | Recorded metadata | metadata |
| interval_method | 1B | provenance | string | Interval and conflict handling policy | — | TomTom Orbis / ETL | Path × slot | Text | independent_interval_policy_v2 | Yes | 12 | Missed slot | — | Recorded metadata | metadata |
| junction_count | 1B | static | int | Junctions on the path under OSM counting rules | count | OSM / registry | Directed path | ≥ 0 | 12 … 27 | No | 0 | — | — | Static lookup | static |
| junction_known_count | 1B | static | int | Junctions identifiable from available data | count | OSM / registry | Directed path | ≥ 0 | 12 … 27 | No | 0 | — | — | Static lookup | static |
| junction_method | 1B | provenance | string | Junction counting rule | — | OSM / registry | Directed path | Text | osm_topological_junction_nodes_v2_original_adjacency | No | 0 | — | — | Recorded metadata | metadata |
| junction_status | 1B | static | string | Junction information completeness | — | OSM / registry | Directed path | Text | complete | No | 0 | — | — | Static lookup | categorical |
| lane_status | 1B | static | string | Lane verification status | — | OSM / registry | Directed path | Text | osm_unverified | No | 0 | — | — | Static lookup | categorical |
| lanes_known_coverage | 1B | static | float | Length share with lane information | ratio | OSM / registry | Directed path | [0, 1] | 1 | No | 0 | — | — | Supported length / path length | static |
| lanes_known_only_mean | 1B | static | float | Length-weighted lane count on known edges only | lanes | OSM / registry | Directed path | ≥ 0 | 1.372715696 … 3.83542603 | No | 0 | — | — | Static lookup | static |
| lanes_max | 1B | static | int | Largest known lane count | lanes | OSM / registry | Directed path | ≥ 0 | 2 … 7 | No | 0 | — | — | Static lookup | static |
| lanes_mean | 1B | static | float | Length-weighted mean on known edges if coverage suffices | lanes | OSM / registry | Directed path | ≥ 0 | 1.372715696 … 3.83542603 | No | 0 | — | — | Static lookup | static |
| lanes_min | 1B | static | int | Smallest known lane count | lanes | OSM / registry | Directed path | ≥ 0 | 1 … 3 | No | 0 | — | — | Static lookup | static |
| length_m | 1B | static | float | Length from the static feature table | m | OSM / registry | Directed path | > 0 | 808.7147742 … 1212.575129 | No | 0 | — | — | Static lookup | static |
| local_date | 1B | calendar | date | Ho Chi Minh City calendar date | ICT | Schedule | Day | YYYY-MM-DD | 2026-11-19 … 2026-12-13 | No | 0 | — | — | Local calendar | calendar |
| model_ready | 1B | quality | bool | Legacy ETL readiness using CI and covariates, never a universal ML filter | — | Collector / ETL | Path × slot | true / false | false, true | No | 0 | — | — | ETL output | quality_flag_or_diagnostic |
| model_status | 1B | quality | string | Legacy readiness outcome | — | Collector / ETL | Path × slot | Text | missing_covariates, ready, target_unavailable | No | 0 | — | — | ETL output | quality_flag_or_diagnostic |
| name_coverage | 1B | static | float | Length share with road names | ratio | OSM / registry | Directed path | [0, 1] | 1 | No | 0 | — | — | Supported length / path length | static |
| needs_review | 1B | quality | bool | Reason codes warrant review without invalidating every metric | — | Collector / ETL | Path × slot | true / false | false, true | No | 0 | — | is_domain_violation / is_missed_slot / is_partial_slot | ETL output | quality_flag_or_diagnostic |
| observation_id | 1B | key | string | Unique observation join key, exclude from predictors | — | Collector / ETL | Path × slot | Text | — | No | 0 | — | — | ETL output | identifier |
| oneway | 1B | static | bool | OSM one-way indicator | — | OSM / registry | Directed path | true / false | true | No | 0 | — | — | Static lookup | static |
| paired_speed_coverage | 1B | quality | float | Length share with paired speeds, unsupported here | ratio | TomTom Orbis / ETL | Path × slot | [0, 1] | None | Yes | 10656 | Unsupported | — | Supported length / path length | quality_flag_or_diagnostic |
| physical_segment_id | 1B | key | string | Physical registry segment identifier, not proof of a reverse pair | — | OSM / registry | Directed path | Text | — | No | 0 | — | — | Static lookup | identifier |
| precipitation_interval_seconds | 1B | weather | float | Duration of precipitation accumulation | s | Open-Meteo / ETL | Path × weather window | > 0 | 900 | Yes | 52 | No usable weather match | valid_weather | end − start | weather |
| precipitation_mm | 1B | weather | float | Accumulated precipitation, shared windows can recur across slots | mm | Open-Meteo / ETL | Path × weather window | ≥ 0 | 0 … 1.3 | Yes | 52 | No usable weather match | valid_weather | Weather match | weather |
| precipitation_window_end | 1B | weather | datetime | End of precipitation window | UTC | Open-Meteo / ETL | Path × weather window | ISO 8601 | — | Yes | 52 | No usable weather match | valid_weather | weather_valid_at | weather |
| precipitation_window_start | 1B | weather | datetime | Start of precipitation window | UTC | Open-Meteo / ETL | Path × weather window | ISO 8601 | — | Yes | 52 | No usable weather match | valid_weather | end − interval | weather |
| processing_policy_sha256 | 1B | provenance | string | Processing policy digest | — | Collector / ETL | Path × slot | SHA-256 | — | Yes | 12 | Missed slot | — | Recorded metadata | metadata |
| processing_run_id | 1B | provenance | string | Internal processing run identifier, distinct from GitHub run | — | Collector / ETL | Path × slot | Text | — | No | 0 | — | — | Recorded metadata | metadata |
| quality_reason_codes | 1B | quality | codes | Quality reason list separated by semicolons | — | Collector / ETL | Path × slot | Code list | ABSOLUTE_SPEED_CONFLICT, ABSOLUTE_SPEED_COVERAGE_LOW, MISSING_CAPTURE, PARTIAL_CAPTURE, RELATIVE_POLICY_RESOLVED, RELATIVE_SPEED_CONFLICT, SOURCE_SCHEMA_INVALID, TARGET_COVERAGE_LOW, TRAFFIC_TIME_MISALIGNED, WEATHER_MISSING | Yes | 9936 | No code | is_domain_violation / is_missed_slot / is_partial_slot | ETL output | quality_flag_or_diagnostic |
| reference_complete | 1B | quality | bool | Reference completeness under ETL checks | — | Collector / ETL | Path × slot | true / false | true | No | 0 | — | — | ETL output | quality_flag_or_diagnostic |
| registry_version | 1B | provenance | string | Source registry version before scope selection | — | OSM / registry | Directed path | Text | — | No | 0 | — | — | Recorded metadata | metadata |
| review_status | 1B | quality | string | Route review state | — | OSM / registry | Directed path | Text | draft | No | 0 | — | — | Static lookup | quality_flag_or_diagnostic |
| road_closure | 1B | traffic | bool | Road closure indicator when determinable | — | TomTom Orbis / ETL | Path × slot | true / false | false | Yes | 24 | Unknown | — | ETL output | traffic |
| road_name | 1B | static | string | OSM road name, not a unique key | — | OSM / registry | Directed path | Text | Nguyễn Oanh, Nguyễn Văn Lượng, Phan Văn Hớn, Phan Văn Trị, Quang Trung, Trường Chinh, Điện Biên Phủ, Đường Trương Định | No | 0 | — | — | Static lookup | categorical |
| road_type | 1B | static | string | OSM road class or mixed for heterogeneous paths | — | OSM / registry | Directed path | Text | mixed, primary, secondary, tertiary | No | 0 | — | — | Static lookup | categorical |
| scheduled_at | 1B | calendar | datetime | Planned capture time, not evidence of availability | ICT | Schedule | Slot | ISO 8601 | — | No | 0 | — | — | Local calendar | calendar |
| schema_version | 1B | provenance | string | Observation schema version | — | Collector / ETL | Path × slot | Text | 2.0-relative-ci | No | 0 | — | — | Recorded metadata | metadata |
| scientific_release | 1B | quality | bool | ETL scientific release flag, no independent calibration | — | Collector / ETL | Path × slot | true / false | false | No | 0 | — | — | ETL output | quality_flag_or_diagnostic |
| segment_direction_id | 1B | key | string | Directed segment identifier | — | OSM / registry | Directed path | Text | — | No | 0 | — | — | segment_id + "__" + direction_id | identifier |
| segment_id | 1B | key | string | Registry segment identifier | — | OSM / registry | Directed path | Text | — | No | 0 | — | — | Static lookup | identifier |
| segment_length_m | 1B | static | float | Route length in the segment record | m | OSM / registry | Directed path | > 0 | 808.7147742 … 1212.575129 | No | 0 | — | — | Static lookup | static |
| signal_count | 1B | static | int | Mapped signal locations along the directed path | count | OSM / registry | Directed path | ≥ 0 | 0 … 6 | No | 0 | — | — | Static lookup | static |
| signal_known_count | 1B | static | int | Identified signal locations | count | OSM / registry | Directed path | ≥ 0 | 0 … 6 | No | 0 | — | — | Static lookup | static |
| signal_method | 1B | provenance | string | Directional signal counting method | — | OSM / registry | Directed path | Text | osm_directional_signal_locations_v1 | No | 0 | — | — | Recorded metadata | metadata |
| signal_reason_codes | 1B | static | codes | Signal data quality reasons | — | OSM / registry | Directed path | Code list | None | Yes | 10656 | No code | — | Static lookup | static |
| signal_status | 1B | static | string | Signal mapping outcome, absence on the map does not prove absence on site | — | OSM / registry | Directed path | Text | mapped_signal, no_mapped_signal | No | 0 | — | — | Static lookup | categorical |
| source_contract_version | 1B | provenance | string | Source contract version | — | Collector / ETL | Path × slot | Text | orbis_relative_ci_contract_v2 | No | 0 | — | — | Recorded metadata | metadata |
| source_snapshot_id | 1B | provenance | string | Raw snapshot identifier for the slot | — | Collector / ETL | Path × slot | Text | — | Yes | 12 | Missed slot | — | Recorded metadata | metadata |
| speed_method | 1B | provenance | string | Absolute speed aggregation rule | — | TomTom Orbis / ETL | Path × slot | Text | harmonic_current_on_own_support_v1 | No | 0 | — | valid_speed | Recorded metadata | metadata |
| speed_source_product | 1B | provenance | string | Traffic flow product | — | TomTom Orbis / ETL | Path × slot | Text | orbis_vector_flow_v2 | No | 0 | — | — | Recorded metadata | metadata |
| static_feature_version | 1B | provenance | string | Static feature record digest | — | OSM / registry | Directed path | Text | — | Yes | 12 | Missed slot | — | Recorded metadata | metadata |
| static_path_id | 1B | key | string | Static path identifier | — | OSM / registry | Directed path | Text | — | No | 0 | — | — | Static lookup | identifier |
| target_method | 1B | provenance | string | Original ETL congestion method, not an ML target specification | — | TomTom Orbis / ETL | Path × slot | Text | length_weighted_relative_speed_v1 | No | 0 | — | valid_ci | Recorded metadata | metadata |
| target_valid_coverage | 1B | quality | float | Length share eligible for CI | ratio | TomTom Orbis / ETL | Path × slot | [0, 1] | 0 … 1 | Yes | 12 | Missed slot | valid_ci | Supported length / path length | quality_flag_or_diagnostic |
| technical_status | 1B | quality | string | Technical matching and processing outcome | — | Collector / ETL | Path × slot | Text | incomplete, missed, passed | No | 0 | — | is_domain_violation / is_missed_slot / is_partial_slot | ETL output | quality_flag_or_diagnostic |
| time_slot | 1B | calendar | time | Local scheduled slot | ICT | Schedule | Slot | 16:00–19:00 / 5 min | — | No | 0 | — | — | Local calendar | calendar |
| time_slot_kind | 1B | provenance | string | Scheduled slot category | — | Schedule | Slot | Text | scheduled | No | 0 | — | — | Recorded metadata | metadata |
| weather_code | 1B | weather | int | WMO weather category, not a continuous value | — | Open-Meteo / ETL | Path × weather window | WMO (Phase 2A) | 0, 1, 2, 3, 51, 53, 55, 80, 81, 95 | Yes | 52 | No usable weather match | valid_weather | Weather match | categorical |
| weather_gap_s | 1B | quality | float | Scheduled instant minus weather validity time | s | Open-Meteo / ETL | Path × weather window | [−60, 900] | 0 … 600 | Yes | 52 | No usable weather match | valid_weather | scheduled_at − weather_valid_at | quality_flag_or_diagnostic |
| weather_grid_distance_m | 1B | quality | float | Distance to weather grid | m | Open-Meteo / ETL | Path × weather window | [0, 5000] | 1322.223114 … 4831.779414 | Yes | 52 | No usable weather match | valid_weather | Weather match | quality_flag_or_diagnostic |
| weather_valid_at | 1B | weather | datetime | Weather validity instant, not receipt time | UTC | Open-Meteo / ETL | Path × weather window | ISO 8601 | — | Yes | 52 | No usable weather match | valid_weather | Weather match | weather |
| study_id | 1B | provenance | string | Original study identifier retained after scope selection | — | Collector / ETL | Path × slot | Text | — | No | 0 | — | — | Recorded metadata | metadata |

## Phase 2A

| Field | Layer | Group | Type | Definition | Unit | Source | Grain | Domain or format | Observed codes or numeric range | Nullable¹ | Blanks | Meaning of blank | Related mask² | Derivation | Role |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| valid_speed | 2A | mask | bool | Nonnegative current speed present and speed checks passed | — | Phase 2A | Path × slot | true / false | false, true | No | 0 | — | valid_speed | Metric rules | audit |
| valid_ci | 2A | mask | bool | Published CI in range and CI checks passed, never substitute raw CI | — | Phase 2A | Path × slot | true / false | false, true | No | 0 | — | valid_ci | Metric rules | audit |
| valid_weather | 2A | mask | bool | Precipitation and WMO code present and weather checks passed | — | Phase 2A | Path × slot | true / false | false, true | No | 0 | No usable weather match | valid_weather | Metric rules | audit |
| valid_all_metrics | 2A | mask | bool | Intersection of the three metric masks, possible selection bias | — | Phase 2A | Path × slot | true / false | false, true | No | 0 | — | valid_all_metrics | valid_speed AND valid_ci AND valid_weather | audit |
| is_missed_slot | 2A | mask | bool | Missed collector slot with grid keys retained | — | Phase 2A | Slot | true / false | false, true | No | 0 | — | is_missed_slot | collector13_status = missed | audit |
| is_partial_slot | 2A | mask | bool | Partial collector slot that may retain measurements | — | Phase 2A | Slot | true / false | false, true | No | 0 | — | is_partial_slot | collector13_status = partial | audit |
| is_domain_violation | 2A | mask | bool | At least one rule failed, review affected metrics individually | — | Phase 2A | Path × slot | true / false | false | No | 0 | — | is_domain_violation | OR of rule failures | audit |
