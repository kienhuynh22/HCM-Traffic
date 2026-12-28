# Results and interpretation

## Which comparisons survive a change of sample?

The pooled mean CI was 0.3565. Speed averaged 18.17 km/h on its own valid rows. The [profile](assets/profile-light.png) pools valid observations within three clock periods. The average five-minute profile peaked at 17:55, but just 43.85% of bootstrap draws peaked there. The broader 17:45–18:00 window better conveys the timing uncertainty.

The day-balanced weekend contrast was −9.96% relative to weekdays. The corresponding speed difference was +1.13 km/h (95% day bootstrap interval +0.21 to +2.04). That speed advantage nearly disappeared on the small subset of complete sessions. Filtering changes which roads contribute.

Across 10,211 jointly eligible CI and weather rows, wet minus dry CI was −0.02656 pooled and −0.00482 with equal direction–slot weights. The latter interval spans zero (−0.02674 to +0.01141). Repeated weather windows and changing cell support limit interpretation. See [resampling details](methodology.md).

## Error on unseen dates

Mean absolute error (MAE) and root mean squared error (RMSE) use CI units. Lower values indicate smaller errors. Each row covers 1,570 valid labels from 1,632 scheduled test forecasts. Missing targets do not count as successful predictions.

| Method | MAE, 5 min cutoff | RMSE, 5 min | MAE, 10 min cutoff | RMSE, 10 min |
|---|---:|---:|---:|---:|
| Recent value with fallback | 0.069902 | 0.094918 | 0.074229 | 0.099168 |
| Historical mean | 0.064511 | 0.085211 | 0.064511 | 0.085211 |
| Hybrid | 0.060125 | 0.079357 | 0.061409 | 0.081150 |
| Random forest | 0.057788 | 0.076420 | 0.059645 | 0.078622 |

The five-minute cutoff precedes the forecast origin. The target comes 15 minutes after that origin. The primary hybrid used historical fallback on 48 forecasts, rising to 94 with the earlier cutoff. The primary forest reduced pooled MAE by 3.89% relative to the hybrid, calculated before rounding. The small test window limits generalization.

The research summaries were compiled after evaluation. All replay benchmarks remain fixed when users filter the dashboard.
