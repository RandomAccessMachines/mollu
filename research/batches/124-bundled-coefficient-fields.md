# Batch 124 · Bundle field lookups before native coefficient products

Frozen 2026-12-03 KST after the corrected B123 run and before
new key generation. The small field-round encoder passed all
terminal slots but the `p=65537` product failed even with
fresh native inputs at this Q. Change the output representation
and test much smaller fields in degree 8,192 with the same Q/P.

Keep each whole antiperiodic TFHE accumulator as a coefficient
polynomial. Proportionally round its two full components and
embed by `Y=X⁴` during the same type of ring switch as B108.
Retain the table entries in the other coefficients. This
coefficient-mode contract needs no constant Trace. The BGV
plaintext interface uses all native coefficients with
`IsBatched=false`, even though each small field has fewer
NTT slots. A fresh encrypted scalar `G` at coefficient zero
and at native scale `−Q mod p` multiplies each coefficient
by `G mod p` with one native invariant tensor and relinearization.

For two fields `p₁,p₂`, put `B=p₁p₂`. Emit the torus phase
`m/B` by rounding once in a public lookup. A single proportional
rounding and keyed degree raise serves both consumers. In
each target field multiply both native RLWE components by
`B/p`. The intended phase is now `Q·m/p` modulo Q, hence
native metadata `−Q mod p` applies. This projection amplifies
the input noise by `B/p` and the normalized field error by
approximately `B` times the source error. Keeping a composed
coefficient ciphertext is therefore a real noise tradeoff.

Use pairs `(113,257)` and `(257,641)`. In each pair compare
the strongest separate two-lane `11×3` lookup (four rotations
and four degree raises over both fields), a bundled `11×3`
lookup, and a bundled `9×5` lookup (two rotations and two
degree raises each). Each arm computes all four table
functions across both fields with the same pairings and
native products. Check both selected coefficients and the
entire intended coefficient arrays, including the zeros
between embedded input coefficients. Separately inspect
terminal bridge and post-product outputs. Debit two raw
polynomial multiplications per bundle consumer. A deployment
using a single bank retains either the `11×3` or the `9×5`
serialized rotation material, plus one target switch and one
relinearization key.

Use two fresh key draws, the twelve B123 probes and a disjoint
warmup at `G=17`. Rotate first arm by probe, draw and pair.
Measure the full lookup, transfer and useful product, and
exclude trusted diagnostics and input issuance. Keep all
failures. A fresh native control directly encrypts the entire
intended table polynomial under the same scale and consumes
the same encrypted gap. These are local diagnostic CPU results.
The target is a two-field coefficient product, with CRT range,
value multiplication, packing throughput and joint security
left for a complete attention comparison.

[CHIMERA scheme switching](https://eprint.iacr.org/2018/758) ·
[Full-domain large plaintext evaluation](https://eprint.iacr.org/2023/645) ·
[HERMES degree raise and packing](https://eprint.iacr.org/2023/1244)

## Outcome

Both field pairs passed every terminal plaintext coefficient in
all 24 packets. All fresh native product controls also passed.
Every actual invariant product packet failed in all three arms
at both pairs. The peak terminal centered error in units of the
decoder period is 0.00301 and 0.01721 for the two `11×3` bundles.
The deeper bank reduces those peaks to 0.000533 and 0.00288, and
the product remains wrong. Holding the coefficient ring and
actual phase fixed, Batch 126 tests the right-operand action.
Terminal accuracy alone does not determine lift and product
errors. The four-to-two reduction in rotations and ring switches
is independent of the failed product gate.
[Raw](../../benchmarks/batch-124-bundled-fields-raw.json) · [Replay](../../benchmarks/batch-124-bundled-fields-replay.json)
