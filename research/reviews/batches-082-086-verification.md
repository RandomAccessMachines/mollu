# Local verification for Batches 082–086

The full repository gate passed on Apple M1 Max, Darwin ARM64
27.2.1, with Go 1.25.2, Lean 4.29.1, Python 3.12.10 and NumPy 2.3.5.
It ran the Lean kernel replay, axiom and frozen-interface audits,
exact and archived experiments, Python suite and both Go modules.
The interface diff adds the three commuted-row lemmas. All existing
registered statements remain byte-identical. The new lemmas depend
only on `propext`, `Classical.choice`, and `Quot.sound`. The separately
run pinned standalone checker reported zero errors.
[Repository gate](../../tools/verify.sh) · [Standalone checker](../../tools/check-independent.sh) · [Commuted RMS proofs](../../Mollu/CommutedRMS.lean)

The opt-in CPU process completed two paired key draws in Batch 082,
then refused timing on the sampled numerical failure. The Batch 083
initial worker stopped at an incorrect wire-length assertion. A
second run with correct serializer accounting completed both draws
and failed the candidate's numerical gate. Batch 085 ran its eight
fresh encrypted FFN diagnostics. The focused Go commutation and
quotient cases passed on two runs. None of these whole-layer windows
qualifies as performance evidence.
[Batch 082 review](batch-082-independent.md) · [Batch 083 review](batch-083-independent.md) · [Batch 085 review](batch-085-independent.md)

Local single-thread numerical replays using the actual checkpoint,
B054 C capture and archived inputs matched the B084 and B086 receipts
byte-for-byte. Independent reimplementations checked the coefficient
orbits and the whole finite-pair SVD decisions. The normal repository
gate exercises their small exact fixtures without external model
assets. Full target-ring and pinned model runs in this batch used
the stated local environment. Hosted gate results are per commit.
[Batch 084 review](batch-084-independent.md) · [Batch 086 review](batch-086-independent.md)

```sh
PATH="$PWD/.check/b023/python/bin:$PATH" LEAN_NUM_THREADS=2 \
  OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 tools/verify.sh
PATH="$PWD/.check/b023/python/bin:$PATH" LEAN_NUM_THREADS=2 tools/check-independent.sh
```
