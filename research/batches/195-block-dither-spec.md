# Batch 195 · Subtractive dither on source blocks

Freeze 2026-12-04 KST at `edd7f3e`. Keep the B190 affine
word, B192 continuous phase error, Taylor formula and
F13 weighted gate. Introduce one independent uniform
half-grid dither per three-choice block, shared by all
the alternatives including the implicit zero. Subtract
their public sum from the body before rounding. Random
coins are drawn after fixing the public input and before
evaluation. The test must hold for any fixed legal source
secret and arbitrary fixed mask words.

For even grid spacing Δ and integer word a, take u
uniform on the Δ midpoints of unit intervals in
[−Δ/2,Δ/2]. Each residual `Δ·RN((a+u)/Δ)−a−u`
must be exactly uniform on that same centered midpoint
set. Check the default a=0 rounds to zero for every
u and preserve the public affine residual correction.
Use the centered uniform exponential-moment bound and
prove a 37.5-cell total error with failure probability
at most `2^-40` across the full 264 guarded phase count,
including the half-cell body residual. This is a
probability over dither alone, conditional on the
original B178/B190 phase contract. It does not replace
the previously recorded deterministic counterexamples.

Reprice S=16,384, 32,768, 65,536 and 131,072 cells for
both the linear and quadratic corrections. Require the
original gain and feature tolerances and no incompatible
occupied antipodes. Count the existing B192 extended
kernel work with the same layout and charge an unchanged
selector bank and required return. Stop at the exact
probabilistic and price screen if the full planned cost
still misses B168. Compare with subtractive dither
and TFHE derivative compensation as prior art.
[Gray and Stockham](https://ieeexplore.ieee.org/document/256489/) ·
[Derivative compensation](https://eprint.iacr.org/2026/1533)
