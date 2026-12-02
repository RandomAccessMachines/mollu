# Batch 050 independent FFN feasibility review

The tested direct BGV cut fails the frozen fidelity requirement before
encryption. I independently rejected all 750 calibration grid cells
using a fixed subset of eight archived rows. The five selected fallback
configurations fail on the held-out contexts as well. Exact numerator
witnesses also rule out the previous plaintext modulus for ordinary
centered release of those configurations. This closes the tested cut,
with other approximation and scaling programs still open.
[Frozen protocol](../batches/050-stories-ffn-feasibility.md) ·
[Screen receipt](../../benchmarks/batch-050-stories-ffn-screen.json)

## Independent checks

I verified the capture manifest and tensor hashes and read the raw
little-endian FP32 blobs directly. An independent FP64 matrix
reference reproduced the captured gate, up, gate-product and down
outputs, with maximum discrepancies `1.52e-6`, `1.49e-6`, `3.64e-6`
and `1.70e-6` in raw activation units. The contract starts with
the pretrained block's normalized inputs and compares all 64
down-projected outputs before the residual. It covers layer zero
on teacher-forced positions in this checkpoint.
[Capture and checkpoint binding](../../experiments/capture_stories_ffn.py)

I refit the shared policies with independent normal equations and
the channel-specific policies with batched ridge solves on the
256 calibration rows. All five quantized coefficient arrays agree.
On each of the 150 cells per family, I computed the FP64 output at
zero-based calibration rows `2, 3, 53, 106, 131, 195, 196, 206`.
Every cell exceeded 0.15 in relative L2 error on at least one of
those rows. The smallest such maximum among all cells was 0.192751
for the shared quartic. The row subset supplies a sufficient
rejection on the full calibration set. These are finite FP64
numerical checks, with a margin above the gate. The archived
aggregate metric is a separate relative Frobenius error.
[Fitted families and exact-grid replay](../../experiments/stories_ffn_screen.py) ·
[Coefficient arrays and numerical receipts](../../benchmarks/batch-050-stories-ffn-screen.json)

I reproduced the float-only and selected quantized output metrics
on both splits. The two shared quadratic policies quantize to the
same selected integer polynomial. The smallest held-out aggregate
error among the selected integer cuts is 0.060157 for the shared
quartic. Its worst-row error is 1.418140 at held-out row 203, where
the target row norm is 1.344140. The `2^-20` denominator floor is
inactive. The quartic's calibration gate-product diagnostic passes
at 0.036356 aggregate and 0.120610 worst row. Its actual final
output fails at 0.037991 aggregate and 0.210036 worst row, so a
shorter gate-product contract would change the result.
[Final and intermediate metrics](../../benchmarks/batch-050-stories-ffn-screen.json)

## Split and exact output range

The optimizer, grid selection and centers use calibration rows
only. The eight authored contexts give four groups per split,
with temporal dependence within each group. The raw feature bytes
contain 252 distinct calibration inputs and 253 distinct held-out
inputs. Four distinct features recur across splits, covering seven
held-out rows, including the BOS at each context's start. Removing
all seven rows leaves every selected held-out failure. The shared
quartic aggregate error becomes 0.061174 and its worst-row error
stays 1.418140. This is context transfer for a frozen model with
partial input overlap.
[Prompt groups](../fixtures/stories260k-ffn-prompts.json) ·
[Capture and split ledger](../../benchmarks/batch-050-stories-ffn-screen.json)

Using Python integers and direct sums of powers, I recomputed both
reported span endpoints for each of the five selected candidates.
The smallest recorded span is from either shared quadratic. Output
coordinate 51 at combined rows 2 and 459 gives `−168278617422306`
and `23293088212300` at denominator `35184372088832`. A single
centered window of T integer words can cover both only when
`T ≥ 191571705634607`, a 48-bit requirement. The other checked
selected witnesses require 54, 63 and 92 bits. This is an exact
necessary condition for one contiguous centered representative of
the declared numerator. It applies even if the center is fit to
both splits. The old T=147,457 is insufficient. The witness leaves
joint or alternative encodings, staged rounding, scale reduction
and approximate release outside its scope. These are the ranges of
ineligible shortlisted outputs, so they give no capacity guarantee
for a different candidate that passes the numerical gate.
[Integer range receipts](../../benchmarks/batch-050-stories-ffn-screen.json)

## Disposition

The fixed fitting objectives, degree families and dyadic grid fail
the specified FFN fidelity contract. A different coefficient fit
within a degree family remains a legitimate search. Exact centered
word capacity is a separate obstruction for the selected direct
integer programs. This batch supplies a finite plaintext rejection,
with cryptographic correctness, performance and security comparisons
open. The result supports retiring the unchanged direct BGV cut.
[Frozen comparison boundary](../batches/050-stories-ffn-feasibility.md)

```sh
VECLIB_MAXIMUM_THREADS=1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 \
  python3 -m experiments.stories_ffn_screen .check/b050/stories260k-ffn-trace.json \
  --check benchmarks/batch-050-stories-ffn-screen.json
```
