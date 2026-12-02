# Batch 069 verification

The full repository gate passed on Apple M1 Max, Darwin
27.2.0 ARM64. It used pinned Lean 4.29.1, Go 1.25.2 and
Python 3.12.10 with NumPy 2.3.5. The gate ran Lean kernel
replay, the axiom and statement snapshot checks, 66 Python
unit tests, the archived campaign replay, and both Go
suites. The small encrypted test now covers both rounding
orders. No Lean theorem interface changed in this batch.
[Verification script](../../tools/verify.sh) · [Prior rank proof](../../Mollu/AffinePackingRank.lean)

The pinned independent kernel check passed on 32,503 declarations
in the proof dependency closure. Batch 068's exact checkpoint
rank and its Lean implication were checked separately from any
CKKS timing or precision claim.
[Independent checker](../../tools/check-independent.sh) · [Rank evidence](../decisions/batch-068.md)

The opt-in encrypted qualification and timing each ran once and
passed. The archive replay independently checks the realized key
and wire sizes, paired sample order, figure summaries, numerical
gates and source/executable/process identity. The full work was
measured on a shared host, so the timing remains diagnostic.
Independent review also checked the raw key cap inventory for the
restricted standalone repacking bound. The archived Batch 067
failure remains in its own record and source revision.
[Independent review](batch-069-independent.md) · [Timing and static evidence](../decisions/batch-069.md) · [Earlier verified source](https://github.com/RandomAccessMachines/mollu/commit/745b975988d8948503e71a1e30c7c50fd81157e7)
