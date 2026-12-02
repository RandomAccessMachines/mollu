# Batch 036 fold the saturated tails of a signed activation

Frozen 2026-12-03 KST. Compare two encrypted affine maps with an
exact integer activation between them. Inputs have eight ternary
features. Public weights are integers in `{-1,0,1}` and each bias
is in `{-1,0,1}`. The first affine result is in `[-9,9]`. Its
activation is `-1` at `x ≤ -2`, `1` at `2 ≤ x`, and `0` otherwise.
The second affine output is in `[-9,9]`. Both linear maps consume
their complete encrypted vectors. No client operation or new
input appears between the layers.

An integer-coordinate negacyclic LUT with stride `m` has
`A(x+m)=-A(x)`. The usual checked control shifts the 19-point
input interval into a half-table of length 32. The candidate
uses stride 16 without that shift. It puts negative coordinates
on the other half of the torus and folds only the compatible
saturated tails. Compare stock `ParamsUint4` and `ParamsUint5`
at the same affine and output contracts. A stock 5-bit profile
with a centered signed activation is a same-key arithmetic
control, in addition to its shifted interval LUT. Use raw signed
torus encoding where required. A short table whose physical
negacyclic aliases disagree must be rejected.

Exact feasibility precedes encryption. Sweep the interval fitting
condition and the finite workload. Check every lookup coordinate
for wrap and sign. Check both backend paths with fresh keys on
public fixtures including both endpoints. Inspect key and I/O wire
sizes on the executed paths separately from live storage. A failed
decoded word stops the profile. Any timing without adequate
interference evidence is a diagnostic of this fixed fixture.
Shared LUT/output variants cannot remove the eight independent
input blind rotations. Use packed CKKS with the same discrete
input domain as the alternative baseline before drawing a CPU
replacement conclusion.

## Frozen new theorem

`Mollu.SignedActivation.ternaryThreshold_compatible_iff`

For integer threshold `t`, radius `r`, and stride `m` with
`1 ≤ t ≤ r` and `1 ≤ m`, define
`f(x) = if x ≤ -t then -1 else if t ≤ x then 1 else 0`.
Then

```
(∀ x : ℤ, -r ≤ x → x + m ≤ r → f (x + m) = -f x) ↔ r + t ≤ m
```

This states compatibility of adjacent alias representatives on
an integer interval. It relies on a signed ternary activation over
the integers. It excludes noise, secret distributions, transform
rounding, and concrete functional-bootstrapping refinement.

The underlying anti-periodicity is established. Screen this as a
workload specialization. General FDFB and batched discrete CKKS
remain stronger controls for other domains and occupancies.
[FDFB](https://eprint.iacr.org/2021/1135) ·
[Recursive LUT decomposition](https://opencryptology.org/2025/1255) ·
[General functional bootstrapping using CKKS](https://eprint.iacr.org/2024/1623)
