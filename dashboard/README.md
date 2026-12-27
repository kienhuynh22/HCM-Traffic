# Static traffic report

Nguyễn Hữu Bảo Lộc built the offline Plotly report. The original tao_dashboard.py supports the earlier training view. For the full study, use the [dashboard environment](../docs/reproducibility.md) and the three verified private packages. Keep output outside Git.

    python dashboard/tao_dashboard_full24.py --full24 ../phase5_Loc_dashboard_full24_v1.zip --noi-dung ../phase5_Loc_research_content_v1.zip --goi-6b ../phase6b_Loc_dashboard_report_v2.zip --out ../report.html
    python dashboard/kiem_thu_full24.py ../report.html

The builder verifies package checksums, loads the research contract and embeds the grid in khung_dashboard_full24.html. The browser test uses Chrome or Edge at two viewport sizes. Filters change the displayed sample. Published benchmarks keep their original denominators. Operational sessions belong exclusively in [dynamic replay](../dynamic/).
