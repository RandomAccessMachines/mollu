# Batch 055 exact field tangents work on the toy and lose the packed width screen

Both frozen degree-eight integer FFN programs now pass on
the fresh Stories260K cohort and recover every sampled
integer numerator by exact CRT. The integer-valued basis
cuts the centered width from **125 to 115 bits**, while
both still need **three plaintext primes** under the fixed
first ciphertext prime near `2^47`. Against the measured
degree-eight real CKKS endpoint, the separately rescaled
three-lane BGV layout already loses its wire budget.
[Frozen exact width screen](../batches/055-degree-eight-exact-width.md) ·
[Model, range and CRT receipt](../../benchmarks/batch-055-stories-ffn-exact-width.json)

The direct power and central-factorial programs have sampled
aggregate errors 3.6850% and 3.6768% and worst rows 14.755%
and 14.350%. Their scale and center choices were fixed on
the old calibration data. Under the modeled four serial
rescale drops at optimistic ring degree 8,192, three lanes
require 2,359,296 native coefficient bytes before headers,
compared with 2,097,884 measured CKKS bytes. Their same-basis
strict bit-packed floor is 1,443,840 versus 1,245,184 for
the CKKS coefficient fields. These are endpoint geometry
bounds under the declared rescaled layout. Realized BGV noise
and traffic at a different basis or without these drops
remain open.
[Degree-eight CKKS control](batch-054.md)

The central basis can fit two lanes starting at a
capacity-only 58-bit plaintext prime threshold in degree
8,192. The direct-power threshold requires 63 bits. There
is no encrypted precision result at either threshold.
A different ciphertext basis would need to accommodate
these primes and the exact decryption noise at its exit.

## Encrypted exact contraction

Over a plaintext field, weight each evaluation of
`F(G+ζ^j U)` by `ζ^(-j)/m`. This keeps the first
coefficient and any coefficient whose direction degree is
1 modulo m. Sixteen directions recover the exact first
coefficient for degree nine. Eight directions alias the
ninth-degree term. The held-out model's compiled residues
retain a nonzero alias on the checked input ray. Lean
proves the general nonzero-node obstruction using
`X∏(X-a)`. A circuit with fewer than nine arbitrary
nonzero directions cannot recover the first coefficient
for every polynomial of degree at most nine.
[Frozen construction](../batches/055-field-jet-ffn.md) ·
[Formal arithmetic](../../Mollu/TangentProjection.lean)

Actual BGV executes the two affine branches, gated product
and down map for 16 examples in a toy ring of degree 1,024
at `T=12289`. On the shorter five-Q profile, both paths
first disagree with the clear reference at the down map.
The six-Q follow-up retains one more final limb and passes
on all three fresh keys in both arms. The four rescale
calls and four relinearized ciphertext products match.
The field arm uses one fused input projection and four
character-reduction rotations. Its serialized key bank
grows from 2,067,366 to 2,461,510 bytes with tied endpoints.
The toy parameters carry unestimated security.
[Initial failure and stage diagnostics](../../benchmarks/batch-055-field-jet-short-q-failure.txt) ·
[Successful six-Q receipt](../../benchmarks/batch-055-field-jet-bgv.json)

At full width 32, literal simultaneous 16-direction packing
uses 131,072 padded intermediate slots. That needs eight
ciphertexts per prime in degree 16,384, or 24 across the
qualifying three primes. Tiling at the sender alone would
send at least 6,291,456 native coefficient bytes at one Q
limb. Server-side fanout can keep the ordinary endpoints.
Its execution and peak intermediate memory depend on the
schedule. This closes the currently priced simultaneous
field route for the packed FFN. It leaves sparse occupancy
and different layouts as separate experiments.

## Exact two-direction variant

The paired square-zero identity gives exact recovery using
`G+pU` and `G-pU` modulo `p²`. If the message has the
factor p everywhere, the formal normalized phase can be
reused at plaintext modulus p. Existing prime-power BGV
support is a closer implementation target for this
handoff. The pinned Lattigo BGV constructor rejects the
composite plaintext modulus in the actual test. At the
current first-limb cap this path delivers under 24 bits
per recovered residue and needs at least five lanes for
the qualifying central program. Its backend and parameter
trade-off stays open.
[Arithmetic and phase hypotheses](../batches/055-tangent-arithmetic.md) ·
[HElib prime-power slots](https://eprint.iacr.org/2020/1481)

## Reproduction

```sh
(cd experiments/quantized && GOMAXPROCS=2 go test -mod=readonly -p=1 \
  -count=1 -v -run '^TestBatch055FieldJet(Algebra|BGV)$')
```

Use the frozen-width commands for the separate Stories260K
calibration and exact CRT replay. The short and wide
encrypted experiments and their scope are specified in the
field projection protocol.
[Width commands](../batches/055-degree-eight-exact-width.md) ·
[Encrypted follow-up](../batches/055-field-jet-ffn.md)
