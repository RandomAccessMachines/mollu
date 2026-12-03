# Batch 159 · Coefficient-packed gap and aligned torus phase

Frozen on 2026-12-03 KST at `7d07bcc7d1f771b0b88f55274213c09c0bef0fc0`
after the public B158 lookup screen and before evaluating this carrier.
Use the separate F20 projection words and 256 logical eight-term dots
from B157. Split the logical roster into batches of 112, 112 and 32.
This is a new public input layout and preserves the original dot
integers. Moving an existing encrypted slot array into this layout is
a separate operation.

Let `s_i` run over the first 112 seven-digit ternary words with
digits zero or one and center the key term order at seven. Encode
query coefficient `q[i,d]` at `8*s_i+d` and key coefficient `k[i,d]`
at `8*s_i+7-d`. The coefficient of product at `16*s_i+7` is the
matching eight-term dot. Indeed, the term-index difference has
absolute value at most seven, and one zero residue modulo eight forces
equality. Ternary digits give a progression-free label set. The
largest possible product exponent is below the physical degree.
Subtract the two encrypted key polynomials and perform one native
BGV relinearized product and one Q1→Q0 rescale per group. Encode
scale `q1 mod t` on both key operands. Keep the unrelated convolution
coefficients internal. A released output would have to expose only
the declared results.
[Existing ternary packing proof](../../Mollu/ProgressionPacking.lean) ·
[Wide slot-dot control](157-two-limb-gap.md)

Bind the phase experiment to these prospective profiles, with the
same degree `16384`, Q1 `576460752304439297` and P0
`2305843009211662337`. Use exact primality, split and coprimality
checks. The first-row baseline modulus matches B157.

| profile | `t` | `q0` | nearest `k` | `r=q0-k*t` | logical torus period in F40 words |
| --- | ---: | ---: | ---: | ---: | ---: |
| wide stock | 40311838474241 | 2305843009211596801 | 57200 | 5848485011601 | 40311838474241 |
| wide aligned | 40311838474241 | 1321059258639351809 | 32771 | -2 | 40311838474241 |
| period-64 aligned | 70368744570881 | 2303309747294076929 | 32732 | 37 | 70368744177664 |

After modulus lowering, use the actual coefficient BGV phase
`φ = t⁻¹ m + E mod q0`. Apply public scalar `−r` to both components
and proportionally round every coefficient to the 64-bit torus.
Under the same key, one coefficient view extracts the usual LWE
sample for `(b + <a,s>)`. This conversion still has source dimension
`N`. Keep the output as a compact per-group shared ring pair. Measure
the usual blind-rotation path separately if it is considered later.
The experimental timing includes the encrypted dot and the complete
word conversion, through the encrypted ring pair. Trusted decryption,
sample view validation, issuance and serialization are outside it.

First check N=1024 across all three profiles. For the full packet use
three key draws per profile in the cyclic order justified by the table.
Warm up on the disjoint pair. Require exact released coefficients for
all 256 logical positions. Preserve failed exact and approximate
observations. For the candidate phase separately require worst signed
gap error at most `2^-13` after torus conversion and before any LUT or
key switch. Evaluate this bound in the specified logical period, so
the period-64 arm pays its normalization drift. B158 permits `2^-11`
total incoming displacement in its accepted logical F10 profile.
The subbudget leaves room for the still unimplemented return. Key
draws use fresh entropy. Parameter adjustments are part of the
experiment and security equivalence remains open.

## Frozen Lean targets

1. `Mollu.AlignedTorus.coefficient_alignment` takes integers
   `q,t,k,r,m,e` and `q=k*t+r` and states that applying `−r` to the
   physical numerator `u`, under `t*u ≡ m+t*e mod q`, satisfies
   the equality `t*((−r)*u)−q*m ≡ −r*(t*e+m) mod (q*t)` when
   `u` has an integer lift satisfying `t*u=m+t*e+q*d` for some `d`.
   The theorem is the original differential congruence on phase
   units and has no hidden centered-lift premise.
2. `Mollu.AlignedTorus.coefficient_torus_displacement` supplies
   the exact corresponding real equality after removing a whole
   turn. It also states a bound from `|e|≤E` and `|m|≤M` under
   positive q and t. It leaves coefficientwise modulus rounding,
   extraction, finite capacity and actual noise to measured scopes.
3. `Mollu.AlignedTorus.dot_target_term` specializes the existing
   ternary midpoint theorem. If `8*(s_i+s_j)+d+7-e` equals the
   target `16*s_k+7`, and both term indices are natural numbers below
   eight, then `d=e` and both ternary labels equal `s_k`. State the
   exponent equality using integers to avoid natural subtraction.

The phase experiment qualifies an input to nonlinear evaluation.
It does not execute the gain, repack it or establish a new scheme.
Approximate torus transport and exact BGV decoding have different
acceptance gates. [BGV/BFV bootstrapping and rounding](https://eprint.iacr.org/2022/1363) ·
[CHIMERA scheme switching](https://doi.org/10.1515/jmc-2019-0026) ·
[FDFB](https://eprint.iacr.org/2021/1135)

## Outcome

The full run used three fresh keys per profile. Every dot was
exact under native BGV decoding. The stock carrier missed the
phase budget on 726 of 768 occupied positions. Both aligned
arms passed every occupied position and warmup. The maximum
occupied real gap error was `8.46746e-3` at the stock basis,
`6.70779e-15` at the aligned wide basis and `1.00713e-7` at the
aligned period-64 basis. The period normalization drift dominates
its observed phase error. The latter profile costs 12.457 ms
median diagnostic CPU including three encrypted products and
the full phase conversion. It uses 4,721,598 B of serialized
request, a 1,573,072 B relinearization key and 786,432 B of raw
torus coefficient payload in three shared ring pairs. The
earlier 7.136 ms B157 control ends in BGV slots and accepts a
different encrypted request layout.
[Small raw run](../../benchmarks/batch-159-aligned-phase-small-raw.json) ·
[Full raw run](../../benchmarks/batch-159-aligned-phase-full-raw.json)
