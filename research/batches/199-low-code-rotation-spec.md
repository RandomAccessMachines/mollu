# Batch 199 · Low-code blind-rotation screen

Freeze 2026-12-04 KST from `a17437e`. A proposed
direct B197 return needs a torus table with a small
scalar output code at the chosen CKKS scale. Test the
one-digit blind-rotation premise before building the
converter. This is a restricted experiment on the pinned
tfhe-go path. It does not assume a concrete security target.

Use the pinned rank-three degree-512 Uint2 profile with
one base-$2^{18}$ digit and 16,384 LUT coefficients.
Shorten the LWE dimension to nine for this diagnostic
and retain three one-of-three blocks. Make the first,
middle and last blocks each select one known bit. Use
one grid-aligned public mask change at a time, with
the same body and realized key. Exercise the first,
middle and last update and a zero-mask control.

Put $+A,-A$ at exponents zero and one in the
logical LUT. Use $A=2^{19}$ for the F20 half-scale
case and $A=2^{47}$ for the high-signal control.
The low arm must reproduce a secret-independent
body-only rotation with zero mask coefficients.
The high arm must deliver the selected sign with
coefficient error at most $A/256$. Run both arms
for two fresh destination keys. Record raw decoded
phase words, rounded addresses, gadget parameters,
and output-mask nonzero counts. Treat a broken
control as an experiment failure.

The pinned decomposer rounds to the last gadget
grid $2^{64-18}=2^{46}$. Its zero interval contains
every centered F20 coefficient. Algebraically check
the initialization and zero update through each
block. Reprice additional gadget digits by explicit
mask-seeded bodies under the B197 model. Keep different
bases, transformations before LUT encoding, and
normalization after a high-code return open.
[Pinned extended blind rotation](https://github.com/sp301415/tfhe-go/blob/1aaad14d98de/tfhe/bootstrap.go) ·
[B197 scalar scale and storage screen](197-shared-mask-cohort.md)

## Fixture amendment

Independent review found that the original short
LWE slice aliases the destination GLWE coefficients.
Assigning the chosen bits there after encryptor
construction modified the coefficient key while
leaving the Fourier cache unchanged. The archived
first attempt is invalid for encrypted correctness.
Use a separately allocated synthetic LWE selector
and leave both representations of the fresh GLWE
key intact. The amplitudes, samples and gates stay
fixed. [Invalid first attempt](../../benchmarks/batch-199-invalid-key-alias.json) ·
[Pinned key allocation](https://github.com/sp301415/tfhe-go/blob/1aaad14d98de/tfhe/encryptor_key.go)
