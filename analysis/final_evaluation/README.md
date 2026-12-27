# Final RF preparation

> Final evaluation is closed. These procedures document the historical controlled run. Preserve the existing registry and consult [results](../../docs/results.md).

Use the isolated pinned modeling environment with Python 3.13.5 and the five verified modules under the modeling commit specified in validation_runner.policy. Run from repository root with OMP_NUM_THREADS, MKL_NUM_THREADS, OPENBLAS_NUM_THREADS and LOKY_MAX_CPU_COUNT set to 1 before imports.

```sh
python -I -B -c "import sys,unittest;sys.path.insert(0,'analysis');unittest.main(module=None,argv=['tests','-v','final_evaluation.test_final'])"
```

The suite generates 2031 observations and temporary operator files under ignored QA. The operator path test uses mocks. The independent integration runs actually fit two fresh RF pipelines each and compare reports. No official registry or real data in the tests.

## Refit boundary

Only after explicit refit permission, the operator independently provisions final_refit_grant.json plus operator/final_refit_pin.json in local QA. Bind the reviewed HEAD, frozen method and training manifest. Check that the git tree under analysis is clean. Operator files rely on trusted local storage, not digital signatures. Invoke final_evaluation.refit.refit_only in isolation. Exclusive reservation survives failure. Preserve incomplete output for review. The validation grant is spent and cannot authorize this operation.

The Phase 2A adapter verifies train and reconstructs only validation in memory using three pinned inputs. Verify the analytical digest before combining. Labels are selected by target key. The pinned feature module recomputes causal H using strictly earlier fit days. Store its minimal input columns separately so both scenarios can reproduce the hierarchy without appending evaluation rows. The two pickle files contain fresh pipelines including transforms. Record the returned manifest digest independently before any later use. The refit verifies every serialized byte before loading the exact verified buffers. A three-row synthetic probe checks prediction parity. The manifest stores resolved history by route, target slot and day type and clipped B3 coefficients per delay. Never unpickle untrusted files.

## Evaluation boundary

The rehearsal uses only generated data. The restricted module has a separate execute() entry point with no arguments. Never invoke it without explicit one-time permission. The isolated regression uses only generated 2031 CSVs and temporary operator roots.

After separate permission, the operator must pin the exact fitted manifest digest from the refit evidence, the reviewed runner HEAD, scope digest and test-only grant. In local QA, operator/final_test_pins.json binds bundle and grant_sha256 (SHA-256 of canonical grant JSON). The separate final_test_grant.json binds authorized, scope, study, policy, method, run_id, runner, bundle and manifest. Use the constants in restricted.py and refit.py. Verify the Phase 1B index against phase2a.schema.PIN before extracting just the three authorized partition entries for manifest.files. Bind source_pin, source and partition. Never derive expected digests from observed input bytes.

Provision a permanent ds111_final.sqlite once, with user_version 401 and the same events schema and composite primary key as validation_runner.run_registry. Do not copy a validation database. Preserve reservations and any failures. Do not regenerate missing registry files for an existing study. Trust anchors and SQLite require a protected single operator workspace. This does not defend against an administrator replacing the trust store.

Use the pinned environment and thread limits above. The reader is reached only after the reservation and RUNNING event. Both scenarios require full coverage for RF, B3, B1 fallback and B2. No reselection. Archive final_test_result.json with its registry digest. Failures require operator review, never automatic replay.
