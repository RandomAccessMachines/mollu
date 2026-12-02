# Batch 050 the classifier pipeline fails its first pretrained FFN gate

The direct integer-column transfer was rejected before encryption.
All 750 planned quantization trials missed the calibration
contract for the first gated feed-forward block of Stories260K.
The limit was 5% aggregate relative L2 error and 15% on each
64-output row. Even the floating fits missed the worst-row limit.
The comparison includes both input projections, the gated
product, and the output projection before the residual.
[Frozen protocol](../batches/050-stories-ffn-feasibility.md) ·
[Screen and trace manifest](../../benchmarks/batch-050-stories-ffn-screen.json)

| Selected fit | Integer scales `Sx, Sw, F` | Calibration aggregate / worst row | Held-out aggregate / worst row | Output span bits |
| --- | --- | ---: | ---: | ---: |
| Shared quadratic, fixed odd term | 8, 256, 16 | 16.18% / 81.26% | 18.11% / 141.18% | 48 |
| Shared quadratic, free odd term | 8, 256, 16 | 16.18% / 81.26% | 18.11% / 141.18% | 48 |
| Channel quadratic, fixed odd term | 8, 512, 64 | 8.61% / 35.87% | 9.66% / 102.31% | 54 |
| Channel quadratic, free odd term | 64, 512, 64 | 4.86% / 41.10% | 6.75% / 110.07% | 63 |
| Shared quartic, fixed odd term | 32, 512, 1024 | 3.80% / 21.00% | 6.02% / 141.81% | 92 |

These are the five closest calibration profiles under the frozen
normalized gate score. Calibration used four 64-position contexts.
Four other contexts supplied 256 evaluation rows. Four distinct
normalized inputs recur across the split, covering seven held-out
rows. Rechecking after their removal preserves every rejection.
The positions within a context share a prefix. The results describe
these finite traces and fitted policies.

The selected quartic meets the same numerical limits at the
intermediate gate product on calibration, with 3.64% aggregate and
12.06% worst-row error. Its worst-row error rises to 21.00% after
the down projection. Checking only the gate product would approve
a profile that fails the full-block contract.
[Independent review](../reviews/batch-050-independent.md)

## Exact capacity witness

Each selected polynomial was evaluated a second time with
arbitrary-precision integer coefficients and no intermediate rounding.
After division by its public denominator, the result agrees with
the floating grid path to within `1e-10` on every output.
The smallest final numerator span among the five selected profiles
is at output coordinate 51 of the shared quadratic fits. Zero-based
rows 2 and 459 attain `-168278617422306` and `23293088212300`.
A single centered interval containing both needs at least
`191571705634607` distinct integers, even with a public offset.
The classifier's plaintext modulus is `147457`. The other selected
profiles need 54, 63 and 92 bits of interval capacity. This exact
interval argument concerns the selected integer encodings and
literal centered release on the sampled inputs.

The pinned C capture records the actual pretrained block. An
independent binary64 evaluation of the captured matrices and
input matches its outputs to `1.71e-6` maximum absolute error.
The gate projection spans approximately `[-4.707, 3.590]`.
The exact odd split and symmetric even fit follow the published
SiLU approximation precedent. The contribution here is a negative
transfer result with all three matrices and exact numerator accounting.
CKKS feasibility, the cost of intermediate rounding, and security
at any replacement parameter profile remain separate questions.
[SPA §§3–5](https://arxiv.org/html/2610.32065v1#S3)

## Reproduction and decision

On macOS ARM64, Apple Clang 21 executed the single-threaded C
capture. The trace and weight blobs reproduced byte-for-byte.
Python 3.12.10 and NumPy 2.3.5 replayed the selected scales,
integer coefficients, exact outputs and range witnesses. Replay
checks exact decisions and hashes. Its binary64 error comparison
allows a relative tolerance of `1e-9` and an absolute tolerance
of `1e-10` for arithmetic association on the same frozen inputs.
These are regression tolerances for the numerical screen.
The focused replay rejects a changed trace shape, a changed
integer witness and nonfinite outputs. On the same host,
`tools/verify.sh` passed and `tools/check-independent.sh`
rechecked 32,122 declarations.

```sh
python3 -m experiments.capture_stories_ffn --out .check/replay-b050
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 \
  python3 -m experiments.stories_ffn_screen .check/replay-b050/stories260k-ffn-trace.json \
  --check benchmarks/batch-050-stories-ffn-screen.json > .check/replay-b050/screen.json
```

The capture reads the existing checkpoint and tokenizer from the
sibling Prune asset directory by default. Pass `--assets` for another
location. The manifest pins their public download URLs and hashes.
This batch is an exact and numerical CPU feasibility screen. Its
rejection saves an encrypted benchmark on a mismatched model.

Retain the classifier result, and close the unchanged FFN transfer.
The next experiment is a higher-degree shared SiLU control selected
against both output gates. Use fresh held-out contexts and
compare its full-block CKKS depth against the exact integer
capacity and the cost of any required rounding. Establish a
passing block contract before pricing a new encryption profile.
