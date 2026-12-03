# Batch 122 · A strided value consumer without Trace

Frozen 2026-12-03 KST before running the exact screen. An
encrypted value projection only needs the selected gate
coefficient. In a ring of degree `nℓ`, embed the whole gate
polynomial at stride `ℓ`, so `Y=X^ℓ`, and put `ℓ` value features
in exponents `0…ℓ−1`. For each such exponent `j`, the product
coefficient is exactly `gate[0]·value[j]`. The other gate
coefficients, including the odd terms of the prepared cubic,
land outside these positions. The full-degree same-ring
normalization bound no longer applies to this output layout.
Embedding `n=2048` at stride four requires degree 8,192, and
one ciphertext would carry four selected features. A native
keyed conversion into that ring would have to be charged.

Before implementing the ring raise, test an exact optimistic
noise model on the archived Batch 117 ciphertext phases.
Use the three model heads whose token pairs appear in Batch
109, both key draws, all 64 projected features, and both
full and guarded cubic variants. Keep Batch 109's rounded
unary values and exact contributions from the other heads.
Model the stride embedding and the value gadget as exact
phase operations without any added noise. The consumer uses
two balanced radix-1024 value digits with the existing top
carry factor. Each gate plane inherits its observed encrypted
phase. Compare exact phase decode after the product with the
same product of ideal phases. Then compare the complete
projected feature with the archived reference and unchanged
`5e-4` gate. A clean control must preserve the exact integer
output and the units. Include an independent small-ring
negacyclic multiplication to verify the spatial layout.

A gate miss under this experiment is reason to defer the
same phase-direct encrypted prototype. The model measures
inherited error and provides no lower bound on later
deliberate error correction. A passing model would still
need an encrypted raise and value product. Constant-extraction
theorems, sampled arithmetic and the closest packing methods
have separate scope.

[HERMES ring conversion](https://eprint.iacr.org/2023/1244.pdf#page=25) ·
[Torus transport baseline](108-torus-residue-bridge.md) ·
[Encrypted integer value baseline](109-modular-value.md)

## Outcome

An independent exact convolution checked 56 selected
coefficients across four source degrees and three strides.
The twelve model and phase combinations fit the 59-bit output
with clean inputs and all complete reference features pass
the gate. When carrying the observed Batch 117 phases into
an exact value multiplication, each variant fails four of
its six model-head packets. The worst complete feature error
is 0.07029 with full tiles and 0.01583 with guarded tiles.
The other seven heads use exact arithmetic in each packet.
No switching, gadget, or extra rotation noise is included.
The tested inherited phases give insufficient margin for the
direct value layout, even though they initially decoded to
the exact selected gate word. The stride identity survives
and does not by itself clean the encrypted weight.

The exact reference also retains legal zero-phase witnesses
for the earlier dyadic GGSW route. In rank one with 1,024
nonzero secret coefficients, one source noise standard
deviation can add four first-plane radix-1024 units at the
`2^31` gadget floor and half a unit at `2^34`. Raising the
floor to `2^35` has a separate half-unit witness from gadget
truncation alone. These examples use valid modular masks and
ideal secret multiplication. They establish worst-case
limits for the modeled path and do not estimate random-mask
failure probability.
[Exact screen](../../benchmarks/batch-122-strided-value.json)
