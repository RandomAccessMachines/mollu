# Resume Mollu after Batch 006

The previous private remote checkpoint is Batch 001 at `ccdbb42`. Batches 002–006 live in the current workspace. Start with the candidate and assumption registries and the [decision log](decisions/batches-002-006.md). The [compatibility matrix](literature/compatibility.md) links the supplied literature summaries and checked transfers.

## First executable question

The [standalone grouped switch](constructions/rns-partitions.md#batch-006--executable-rns-switch) passed the complete-Q phase test and reduced logical rows and bytes. It was slower than native one-56. Concentrate on the actual representation or memory tradeoff before attempting full refresh.

1. Reproduce the exact grouping, finite model and standalone encrypted switch on the pinned backend. Preserve the centered midpoint regression and the existing strongest native comparator.
2. Profile centering and per-limb NTT separately. Compare exact two-word CRT against a public bounded-error lift or a fast exact mixed-radix reduction. Carry the actual lift error into the phase bound instead of assuming the same residue representative.
3. Advance only with a reproducible gain under an explicit target such as maximum resident key capacity or full switch time at the same output budget. Measure real key material and arena memory. Extend to Q prefixes and the application-level ciphertext if the tradeoff survives.
4. Screen the realized fixed-weight and sparse distributions. Include level-specific auxiliary samples and joint KDM for any same-key or return edge. Use a distinct approximate release game when needed.
5. Re-run the paired projection fixture only after the grouped primitive qualifies. Otherwise preserve this baseline and move to the strongest typed projected or character-domain direction in the [agenda](agenda.md).

~~~sh
python3 -m experiments.rns_partitions benchmarks/batch-002-refresh-m1-max.json \
  --aux 4398047232001 4398044938241
tools/verify.sh
tools/check-independent.sh
~~~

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
