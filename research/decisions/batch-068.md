# Batch 068 full-rank paired affine projection

The frozen Stories260K layer-zero gate and up map has complex
rank 64. A 64-by-64 minor taken from output rows 0 through 63
has determinant 30392 modulo 65537 under `i ↦ 256`. Under
`i ↦ −256`, the same minor has determinant 55479. The paired
columns are `wᵢ = W1[:,i]/5 + i·W3[:,i]/64`, with exact binary32
checkpoint weights and the frozen rational scales.
[Frozen scope](../batches/068-packed-affine-rank.md) · [Scale receipt](../../benchmarks/batch-054-stories-ffn-transfer.json) · [Exact certificate](../../benchmarks/batch-068-stories-ffn-affine-rank.json)

## Exact reduction

The script checks the captured weight digest, the manifest's checkpoint
identifier, the binary32 layout, and the Batch 054 scale receipt. It
constructs every minor entry twice, once from the sign, exponent and fraction bits and once
from the exact integer ratio of a binary64 decoding of the same
binary32 word. Both representations reduce into the same field.
Modular Gaussian elimination and independent fraction-free Bareiss
elimination of the centered integer lift agree. The certificate
records the signed integer determinants and the SHA-256 of each
reduced minor in row-major little-endian 32-bit words.
[Executable replay](../../experiments/stories_ffn_affine_rank.py)

Trial division through 256 verifies the prime. Independently,
`3^32768 ≡ −1 mod 65537` implies that 3 has order 65536 modulo
any prime divisor of 65537. Such a divisor is at least 65537, which
also proves primality. The weight denominators are products of
powers of 2 and 5. The two maps from `ℤ[1/10,i]` to the prime
field preserve both denominators and `i² = −1`. They commute with
determinants. A nonzero image proves that the exact determinant was
nonzero, and the column count supplies the matching rank upper bound.

The locally generated encrypted fixture with SHA-256
`54c5272faa352aeb8701f6563689cc2c1ff9de67affacdf5eb8c77ea23c4c451`
also matches all binary32 values of W1 and W3 and both exact scales.
[Fixture preparation](../decisions/batch-054.md#replay)

## Decision

A fixed complex-linear map out of k packed coordinates has complex
image dimension at most k. If it returns the exact paired affine
outputs on all coordinate probes, its image contains the 64
independent columns above. This forces k at least 64 even when the
input encoder can preprocess the real probes arbitrarily. Close the
case of one complex-linear contraction through just 32 coordinates.
The argument assumes all paired affine observations are required
before activation. It supplies no error lower bound for approximate
fits and no latency, footprint or security result for encrypted
inference.

Keep the two-term route from Batch 067. For paired input
`z = x_L + i x_R` and column blocks `W_L,W_R`, the exact
expansion is

$$
W_L x_L + W_R x_R
= \frac{W_L-iW_R}{2}\,z + \frac{W_L+iW_R}{2}\,\bar z .
$$

The decomposition into a complex-linear term and a conjugate term is
established in widely linear processing. The exact witness here is
specific to the checkpoint. Compare the slot and coefficient
schedules under the same exposure, precision and output contract.
[Picinbono–Chevalier](https://doi.org/10.1109/78.403373) · [Encrypted comparison](../batches/067-single-query-trace-ffn.md)

## Reproduction

Use the archived Batch 054 capture or regenerate it using the
documented capture instructions. Replay binds the exact weight bytes
and records the input manifest digest. Write the archived
`new_capture` object with sorted keys and two-space indentation
if regenerated platform metadata differs from the archived manifest.
[Batch 054 reproduction](../decisions/batch-054.md#replay) · [Pinned capture record](../../benchmarks/batch-054-stories-ffn-transfer.json)

~~~sh
python3 -m experiments.stories_ffn_affine_rank self-test
python3 -m experiments.stories_ffn_affine_rank replay \
  .check/b054/fresh/stories260k-ffn-trace.json \
  --check benchmarks/batch-068-stories-ffn-affine-rank.json
~~~
