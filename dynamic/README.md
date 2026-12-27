# Historical replay

Nguyễn Hữu Bảo Lộc built the interactive timeline. Each observation frame represents one scheduled time across 12 directions. Use the [dashboard environment](../docs/reproducibility.md) and a private fixture archive for local tests.

    python dynamic/tao_demo.py --fixtures ../dynamic_dashboard_Loc_v1.zip
    python dynamic/kiem_thu_dynamic.py --fixtures ../dynamic_dashboard_Loc_v1.zip

The test starts a local fixture provider and uses a browser when available. Keep synthetic examples separate from observed sessions. For observed data, --research loads the frozen study, --sessions adds verified operational sessions and --noi-dung supplies optional approved content. See [integration contracts](../docs/architecture.md) and [sync](../docs/operational_sync.md).

Replay shows historical measurements. A research date excludes itself from the comparison reference. Operational dates use the fixed study reference. Playback speed has no bearing on collection frequency. There is no live forecasting endpoint.
