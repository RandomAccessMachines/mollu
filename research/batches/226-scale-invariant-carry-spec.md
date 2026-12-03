# Batch 226 · Preserve the remainder scale through the quotient

Frozen 2026-12-04 KST after B223's native weighted rejection at
`ef0ef3581ef277b21faedb2c13c00146235d8a02` and B225's prepared
receiver `0af976f`. Use the true B220 lineage at query (259,421),
head and feature zero, once at field 193 and once at the B221
field 1,249. No replacement for a failed phase or carry. All
arms in a field reuse the two signed taps, native data, value
ciphertext, q auxiliary, source and target secrets, and evaluation
keys. Ordinary scalar arithmetic and scale-invariant tensoring
use the pinned Lattigo implementation.

## Interventions

The paid B223 tap ciphertexts have scale one and ideal constants
σ and ℓ₀. Compare ordinary native composition of
`r=σ(ℓ₀−16)+16` and Lattigo's scale-invariant tensor for the same
pair. Add the two public constants in their actual unbatched
scales. The scale-invariant product gives
`δ=(-q mod t)^(-1) mod t` and expected phase `t⁻¹δr+e_r` at
coefficient zero. No plaintext scale-one assumption.

Apply the B225 early quotient A, the rounded affine ciphertext
of V and the actual composed remainder R with one fused map.
For d the centered representative of the remainder's metadata
scale, construct

```text
G = d·(64 A + t⁻¹(V+32)) − R    with honest scale 64d mod t.
```

At coefficient zero, with guarded K and a compatible plaintext
representation of R, its t-scaled signal is 64d J plus t times
the remaining error. This avoids multiplying the protected
remainder's dense noise by centered 64⁻¹ mod t, which is 605
at 1,249. No unsupported metadata-only semantic change is
permitted. Give the prepared scale-64 path the same native
ambient chart fixture as B225. For the paid path use the same
existing encrypted F13 value's q limb, scale one. The primary
final tensor is ordinary BGV. Also compare scale-invariant
tensoring as a separate arm with its real output scale and exact
decoded residue. Use a fresh clean q chart under the same key
and realized D as the receiver control.

Require coefficient-zero residue agreement and record all
intermediate native decoding and chosen phase arguments. Verify
the ordinary tensor's exact integer convolution. Verify that
the scale-invariant output's actual metadata equals the pinned
formula and check its expected residue through the native
decoder and an independent q-phase computation. Use the B223
exact signed extraction and t·φ checks before the nonlinear
composition. An initial P/6 miss stops that field without
reselecting the secret or address. Report arithmetic and residue
failures even in an arm with successful predecessors. Include all
signed selector and Trace keys and the actual tensor branches in
the diagnostic counts.

## Scope

The maintained algebraic reference is B225's selected constant D
argument, with j replaced by 64d·j. A result at degree 512 and
its current H32 key is a receiver intervention. The serial
protected predecessor, complete packed value, scale-adjusted
skip or bias and whole workload still need to meet the B168
latency, byte and security gates. In particular, support or range
claims for a scale-one B221 packed output are not automatically
valid after retaining 64d.

BFV scale-and-round tensoring and BGV scale bookkeeping are
established. The proposed change applies them to avoid the two
distinct amplification points in the shared carry correction.
[Pinned scale-invariant evaluator](https://github.com/tuneinsight/lattigo/blob/v6.2.0/schemes/bgv/evaluator.go) ·
[Fan and Vercauteren](https://eprint.iacr.org/2012/144) ·
[B225 frozen receiver](225-early-carry-spec.md)

## Metadata correction before the paid arithmetic gate

The first field-193 launch stopped at the scale invariant metadata
assertion. Its donor was created with the generic RLWE default
real number scale 1, so Lattigo's BFV division used real division
instead of modular division. Keep the first receipt. For one
fresh field-193 execution only, explicitly attach the modular
type to the two original scale-one tap copies. This preserves
their already validated physical coefficient encoding and
decoded scale of one. The corrected run compares both
compositions on a single shared source draw. No weighted
candidate completed in that field before the setup correction.

The field-1,249 draw fails the actual raw P/6 guard. Its
centered coefficient `−2,075,185,192,888,591` lies outside the
allowed interval. Preserve that rejection with no further
field-1,249 native issuance. Use the prepared remainder control
on the actual field-193 input alongside the B225 archive. The
second field contributes only the upstream guard result.
