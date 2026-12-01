# Resume Mollu after Batch 009

The private remote checkpoint for Batches 002–006 is `07ebd1a`. [Hosted verification](https://github.com/RandomAccessMachines/mollu/actions/runs/46709404821) passed for that commit. Start with the candidate and assumption registries and the [decision log](decisions/batches-002-006.md). The [compatibility matrix](literature/compatibility.md) links the supplied literature summaries and checked transfers.

## First executable question

The common-P whole-chain planner and indexed Go kernel now cover prefix restriction and show top-level same-basis CPU gains. The full refresh uses different active auxiliary moduli for some edges. Its dense-to-sparse key is generated under q0p0, so using two small primes with acceptable full P can still leave an inadequate first-prime budget. Test a larger P0 with a smaller second prime at comparable total QP, then follow the actual bridge error into the remaining refresh. Document which auxiliary material is shared across rotation, relinearization and forward switching keys.

1. Start with the [paired kernel artifact](../benchmarks/batch-008-kernels-m1-max.json) and the [exact planner](../experiments/rns_joint.py). Keep Q's existing order and model active P separately for each operation.
2. Produce a complete published-key inventory and numerical screen for the actual source and destination distributions. The historical ordinary-RLWE estimates for sparse H=32 give a useful first bridge screen. Dense fixed-weight, related-key edges and joint KDM remain distinct.
3. Compare the optimized Lattigo reference and the grouped alternative at the same public level and accuracy. Record allocation and key residency under representative live keys rather than conflating the common bank with the active subset.
4. Advance the fundamental track in parallel through branch-preserving or alternate small-root workloads. The [one-branch theorem](constructions/branch-projection.md) makes the obstacles precise for the current negacyclic tower.

## Open evidence

| Thread | Missing evidence |
| --- | --- |
| A, refresh fusion | Quantitative security for actual dense/sparse exposures. Per-cut peak live ciphertext, scratch and measured traffic. Further paired whole-refresh timing at matched feasible profiles. |
| B, matrix attention | Executable GL or another matrix-native baseline with equivalent rectangular semantics, secure parameters, conversion accounting and repeated cache execution. |
| C, precision | Uniform complex bounds, domains and tail probabilities for actual refreshed ciphertexts. No empirical mode should enter the certified catalog. |
| D, evaluation keys | Complete indexed on-demand kernel with real mask, body and NTT traffic versus a strong counter mode. Concrete XOF and circular KDM proofs separate from the ROM forward game. |
| E, whole-graph planning | Scalable solver preserving useful demand frontiers with overlapping lifetimes, eviction and compatible hoist state. Realistic peak memory and benchmark network. |
| Fundamental | A budget-restoring small-ring refresh with linked errors and security, an independently secure compact new representation, and formal refinement of nontrivial executable backend algorithms. |

Pinned verification uses Lean 4.29.1, Mathlib, Go 1.25.2, local Python and optional standalone nanoda. Full-scale refresh runs are opt-in. The small grouped phase check is part of the standard Go suite. Keep the private repository and read-only comparison baseline. [Verification record](reviews/batch-002-006-verification.md)
