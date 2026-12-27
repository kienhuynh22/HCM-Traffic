# Analysis source map

The directory numbers are stable import paths used by historical manifests. Read the pipeline in execution order.

| Purpose | Source | Data boundary |
|---|---|---|
| Verify daily publications and assemble a complete time grid | [Integration](phase1/) | 13 directions |
| Choose a connected geographic cluster | [Scope](scope.py) and [projection](main12.py) | Static geometry, 12 retained directions |
| Define field-level eligibility | [Preprocessing](phase2a/) | Training only |
| Inspect recurring patterns and stress-test contrasts | [Exploration](phase2b/) and [statistics](phase3a/) | Training only |
| Validate forecast contracts and rank candidates | [Protocol](validation_prep/) and [runner](validation_runner/) | Chronological selection |
| Freeze the fit and score once | [Final evaluation](final_evaluation/) | Closed registry |
| Describe the frozen period | [Full sample](phase5a/), [sensitivity](phase5b/) and [exports](phase5c/) | After final scoring |

[Reproduction requirements](../docs/reproducibility.md) cover private inputs and import paths. Vietnamese package templates under handoff directories, TRAIN.md and the statistical checklist are runtime inputs retained for byte-level reproducibility. Their links resolve inside generated packages.
