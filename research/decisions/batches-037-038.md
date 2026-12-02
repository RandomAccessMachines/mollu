# BatchBoot's default smoke bypasses masked blind rotation

Batch 037 built the published BatchBoot artifact on macOS ARM64
with its portable FFT and SHAKE paths. The archived default
identity refresh uses 2,048 coefficients and three torus message
bits. Its `trlwe_new_sample_` uses libc `random()` for 64-bit
torus mask coefficients. All those values are below the first
nonzero rounding boundary on the 12-bit rotation grid. The
stock smoke checks repacking and a lookup on this fixture. The
probe below actually exercises nonzero mask rotation.
[Pinned artifact](https://doi.org/10.5281/zenodo.17936945) ·
[Experiment](../batches/037-batchboot-mask.md)

| Issuance, same keys and clear messages within each block | Active rounded masks | Input errors | Output errors by block |
| --- | ---: | ---: | ---: |
| Stock demo | 0 / 2,048 | 0 | 0, 0 |
| Ordinary full torus | 2,048 / 2,048 | 0 | 768, 803 |
| Rotation grid, reconstructed body | 2,048 / 2,048 | 0 | 1, 0 |

The full-torus and grid arms draw separate masks in each block.
Restoring nonzero masks exposed a large error under ordinary
modulus switching. Aligning the mask to the rotation grid
removed most of the errors. [Mask receipt](../../benchmarks/batch-037-batchboot-mask-macos-arm64.json)

## Two isolated corrections on the same realized input

For `P` message residues, set `W=2N/P`. The upstream accumulator
rotates by the quantized phase plus `W/2`. Its `round` table puts
each nominal coordinate beside the wrong cell. Replacing `round`
with `floor` gives the intended table word at every residual
`[1-W/2,W/2]`. Across all declared inputs the archived stock table
only guarantees `[1-W/2,0]`. This supersedes the frozen wider
negative range. At word zero and residual `-W/2`, the archived
constant decodes to `P/2`. The assumed negative-side endpoint
used the wrong negacyclic representative.
[Exact replay](../../benchmarks/batch-038-batchboot-windows.json) ·
[Frozen intervention](../batches/038-batchboot-boundary.md)

Batch 038 also checks the initial exponent-zero path. The stock
monomial helper returns before filling its destination when the
exponent is zero modulo `2N`. Copying the source explicitly for
that case fixes an independent first-stage discrepancy. The
trusted integer oracle quantizes the original ciphertext and
computes the resulting negacyclic phase. It predicts the LUT
output before the C evaluator mutates any accumulator.

| Lookup and initial rotation policy | Output errors, block 1 | Output errors, block 2 |
| --- | ---: | ---: |
| Original | 754 | 779 |
| Original with zero-exponent copy | 753 | 779 |
| Centered | 1 | 0 |
| Centered with zero-exponent copy | 0 | 0 |

All arms share the same realized full-torus ciphertext inside
their block. The observed phase residuals were -6 to 7 and -7
to 5 rotation steps. The independent lookup oracle predicts
753 and 779 original-table errors. It predicts zero with the
centered table. The first block has one initial zero exponent.
Both repaired-copy arms matched their respective oracle exactly.
This supports two separate causes on the tested inputs. The
centered lookup plus identity copy passed all 4,096 outputs.
[Boundary receipt](../../benchmarks/batch-038-batchboot-boundary-macos-arm64.json)

## Scope and disposition

The result concerns the published artifact's three-bit identity
path, on the observed portable backend. Time-seeded key sampling,
the realized gap and template exposure, and zero-initialization
assumptions in key and tau material remain open for a credible
cryptographic deployment. The quantized phase oracle uses the
realized coefficients equal to one. The receipts lack an
independent assertion that the remaining secret coefficients
were initialized to zero. The artifact returns a packed
ciphertext under its destination key.
Algorithm 3 in the paper includes an additional switch back to
the input key. Its cost and exposure are required for repeated
refresh. [Paper, Algorithm 3 and Appendix B](https://www.usenix.org/system/files/conference/usenixsecurity26/sec26_prepub_li-zhihao.pdf)

The integer oracle also checks all 2,432 word/residual pairs of
the centered five-bit folded ternary table. Encrypted testing of
that function remains open. Repacking at degree 2,048 uses 11
distinct Galois keys `$g=2^i+1$` with `1 ≤ i ≤ 11`. The artifact
generates all 2,048 odd Galois keys. Counting raw rank-one,
one-digit DFT coefficient payload gives 352 KiB used versus
64 MiB generated. This is a source-derived payload calculation
with no measured residency.

Independent review checked the sampler, table indexing, phase
orientation, and active-key closure. The next experiment should
use defensively sampled, fully initialized keys and test a complete
packed signed activation followed by a dependent affine map.
Charge actual packed conversion, keys, and any return switch.
Keep the levelled CKKS control for the shallow workload.

```sh
mkdir -p .check/batchboot
curl -fsSL https://zenodo.org/api/records/17936945/files/batchBoot.zip/content \
  -o .check/batchboot/batchBoot.zip
python3 -m experiments.batchboot_mask --exact | diff - benchmarks/batch-038-batchboot-windows.json
python3 -m experiments.batchboot_mask .check/batchboot/batchBoot.zip .check/batchboot/mask --key-sets 2
python3 -m experiments.batchboot_mask .check/batchboot/batchBoot.zip .check/batchboot/boundary --boundary --key-sets 2
```

The diagnostic requires a new build directory and verifies the
archive hash. It compiles native C code and preserves raw stdout
in the specified directory. Cryptographic draws affect the raw
failure counts.
