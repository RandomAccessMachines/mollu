# Batch 123 · One product after a small-field bridge

Frozen on 2026-12-03 KST at `5a747bd` before sampling. The
output is the actual table coefficient `a₁` selected by the
encrypted B106 address and its product with the independently
encrypted quantized gap `G`. Require every native output slot
to equal the corresponding result modulo the declared field.
Neither the complete cubic nor value mixing is included.

Use the B106 `11×3` lookup with source degree 2,048 and
two-lane address alignment, followed by the B108 proportional
rounding and ring switch into degree 8,192. Bind the native
`Q=70368744210433` and `P=4398046150657`. The same realized
independent target secret, switch, Trace and relinearization
keys are used across fields. Compare these four bridges.

| Bridge | Field p | Torus payload | Recombination |
| --- | ---: | --- | --- |
| B108 direct | 786433 | m/2^18 | One lane |
| Small direct dyadic | 65537 | m/2^16 | One lane |
| Small split dyadic | 65537 | d₀/2^16 and d₁/2^16 | `2d₀−d₁` and a doubled native scale |
| Small field-rounded | 65537 | `round(2^64·(m mod p)/p)` torus words | One lane |

The split digits use balanced radix `R=32768`. Since
`p=2R+1`, doubling the represented word gives
`2m ≡ 2d₀−d₁ mod p`. Keep that factor in the ciphertext
scale instead of multiplying a noisy row by 32,768. Also
measure the direct `d₀+32768d₁` computation using the same
ciphertext pair as a matched error diagnostic. The dyadic
split reduces bias in each lane's decoding. Recombination
may still consume that margin. The field-rounded control
tests whether a public lookup can remove the `m/2^16`
deterministic decoder residual before ring transport.

For each bridge target let `Δ=−Q mod p`. Encode the true
native gap at scale `Δ`, which lifts to a centered BFV
representative of `G` at the selected gap magnitudes. This
avoids measuring the unrelated large representative from
native metadata scale one. Use one scale-invariant BGV
ciphertext product with relinearization at level zero.
It has output scale `s·Δ/Δ=s` for input metadata scale `s`.
Pair each arm with a fresh native encryption of `a₁` at
the exact bridge output scale, using the same encrypted
gap. The bridge terminal gate and useful product gate
are separate and both required.

Use two independent draws on the ten Batch 119 probes
plus `model:349:472:3` and `limit:-4864`, with a disjoint
warmup at `G=17`. Share each original short ciphertext
and rotate the first arm. Write the actual selected
words, torus phases, projected native phases, level,
scale, checked slots and full-field mismatches. Record
lookup, transport and product CPU separately with the
serialized key inventory. Timings are diagnostic. Setup,
fresh inputs, reference decryption and per-stage error
analysis are outside the timed bridge and product.
Stop this lane if it still fails encrypted multiplication
and locate the narrowest cause with the measured controls.

[CHIMERA](https://eprint.iacr.org/2018/758) · [HERMES §5](https://eprint.iacr.org/2023/1244.pdf#page=25) · [Native bridge predicate](108-residue-lean-targets.md) · [Native value continuation](109-modular-value.md)

### Initial harness correction

The first run discovered a scale initialization defect in
the split join. The allocating scalar `MulNew` kept default
metadata rather than the realized nonunit input scale.
Subtraction then invoked scale matching. An observed joined
scale was 2 instead of 32,768, and its phase differed from
`2·phase(d₀)−phase(d₁)`. Preallocate with a copy of the
actual input metadata before the scalar operation. Exercise
that exact phase equation and metadata in a fresh regression.
The corrected run repeats the original protocol. The first
run supplies only a harness diagnosis for the split arm.

## Outcome

The corrected old, direct dyadic, split dyadic and field-rounded
arms passed `24,10,24,24` of 24 terminal packets. Each split
lane passed. The naive `d₀+32768d₁` join passed zero packets.
At field 65,537 the maximum recorded coefficient residual
relative to the decoder period was 0.25818 after the doubled-
scale split and 0.01190 after the single field-rounded lookup.
The respective median ready pipeline CPU times were 47.158
and 38.768 ms. The latter charges one fewer Trace. Every
bridge product and corresponding same-scale fresh native
product failed. Use much smaller coefficient fields to obtain
a discriminating native product control. The persistent key
union was 127,796,888 serialized bytes including the rotation
bank, native Trace and relinearization.
[Raw corrected run](../../benchmarks/batch-123-small-field-products-raw.json) ·
[Initial scale pilot](../../benchmarks/batch-123-scale-default-pilot.json) · [Replay](../../benchmarks/batch-123-small-field-products-replay.json)
