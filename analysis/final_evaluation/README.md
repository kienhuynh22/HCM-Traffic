# Final RF preparation

Use the isolated pinned modeling environment with Python 3.13.5 and the five verified modules under the modeling commit specified in validation_runner.policy. Run from repository root with OMP_NUM_THREADS, MKL_NUM_THREADS, OPENBLAS_NUM_THREADS and LOKY_MAX_CPU_COUNT set to 1 before imports.

```sh
python -I -B -c "import sys,unittest;sys.path.insert(0,'analysis');unittest.main(module=None,argv=['tests','-v','final_evaluation.test_final'])"
```

The suite generates 2031 observations and temporary operator files under ignored QA. The operator path test uses mocks. The independent integration runs actually fit two fresh RF pipelines each and compare reports. No official registry or real data in the tests.

## Refit boundary

Only after explicit refit permission, the operator independently provisions final_refit_grant.json plus operator/final_refit_pin.json in local QA. Bind the reviewed HEAD, frozen method and training manifest. Check that the git tree under analysis is clean. Operator files rely on trusted local storage, not digital signatures. Invoke final_evaluation.refit.refit_only in isolation. Exclusive reservation survives failure. Preserve incomplete output for review. The validation grant is spent and cannot authorize this operation.

The Phase 2A adapter verifies train and reconstructs only validation in memory using three pinned inputs. Verify the analytical digest before combining. Labels are selected by target key. The pinned feature module recomputes causal H using strictly earlier fit days. Store its minimal input columns separately so both scenarios can reproduce the hierarchy without appending evaluation rows. The two pickle files contain fresh pipelines including transforms. Record the returned manifest digest independently before any later use. Verification reads bytes only. Never unpickle untrusted files.

## Evaluation boundary

Real test I/O is deliberately absent. The rehearsal accepts only generated dates and routes and its registry is disposable. A future production implementation needs a separate approved reference list, independently pinned receipt and input manifest, verified fitted bundle and permanent shared SQLite registry. Reserve the unique study/partition key before any test access, independent of run ID or output location. Preserve every failure. Prohibit ranking and any model or history updates. Report both delays on independent valid targets and retain immutable evidence. Never use the rehearsal as the production entry point.
