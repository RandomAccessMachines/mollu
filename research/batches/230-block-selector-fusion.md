# Batch 230 · One centered lowering per block-binary selector triple

The same three B220 GSW entries can evaluate a one-hot selector block
with one shared input lift and one centered output lowering. The
ideal monomial is unchanged. Realized noise differs, and the exact
model allows a larger per-block error than three sequential updates.
Retain this transform reduction for one paired B228 accuracy test.
No encrypted run or latency claim follows from this batch.
[Frozen scope](230-block-selector-fusion-spec.md) ·
[Exact receipt](../../benchmarks/batch-230-block-selector-fusion.json)

## Which sampler supports the fusion

B220 extracts `SecretKey.LWEKey` from pinned tfhe-go `ParamsUint2`.
The 687 coordinates are the first 687 words of the large secret.
The sampler fills each consecutive block of three with zeros and
draws one of four offsets. The last offset leaves all three words
zero. Each block thus has support `000`, `100`, `010`, or `001`.
The implementation must verify block order and support at issuance
if it accepts external keys or a different sampler. The existing
global Hamming-weight bound of 229 would allow multiple live bits
in one block. B227's independently sampled signed H32 secret also
has a different support contract.
[Pinned profile](https://github.com/sp301415/tfhe-go/blob/1aaad14d98de/tfhe/params_list.go#L80-L103) ·
[Pinned key sampling](https://github.com/sp301415/tfhe-go/blob/1aaad14d98de/tfhe/encryptor.go#L138-L150) ·
[Pinned block sampler](https://github.com/sp301415/tfhe-go/blob/1aaad14d98de/math/csprng/binary_sampler.go#L55-L67)

## Exact phase and lowering

Write `Q=qP`, keep `R` as the auxiliary, and let `M_i=X^(−a_i)`
act on the 32 physical strands. All strands use the same realized
two-row GSW entry for an index `i`. For the entering ciphertext `C`,
let `D0,D1` be its centered Q coefficient lifts. The unreduced
qPR contraction `T_i(C)` has phase

```text
φ(T_i(C)) = R·b_i·φ(C) + D0·ε_i0 + D1·ε_i1  mod QR.
```

In the candidate, compute each contraction from the original `C`,
then form `U=Σ_i (M_i−I)T_i(C)`. The source-major schedule shifts
each raw contraction into its destination strand and subtracts it
from its source strand. The same embedded receiver secret commutes
with these monomial shifts. Let `ρ0,ρ1` be the actual centered R-limb
coefficients of the completed two-component sum `U`. The output
is `C+Lower_R(U)` with local error modulo Q

```text
(Σ_i (M_i−I)(D0·ε_i0+D1·ε_i1) − ρ0 − ρ1·s) / R.
```

The numerator is an integer multiple of R in every coefficient.
The signal in `U` is divisible by R and the actual remainders
represent its two components at R. The small oracle checks this
division and both modular phases with nonzero errors and masks.
In the sequential path each contraction lifts the current
`(M_i−I)C_i` and performs its own centered lowering. Centering
that difference can change the digit representative. The fused
formula uses a distinct realized error law even with the same keys.
[B220 switch source](../../experiments/quantized/stories_protected_carrier_test.go)

For one-hot-with-zero blocks the ideal update `I+Σ_i b_i(M_i−I)`
equals the sequential product of the three operators. The exact
fixture checks all four legal patterns, 32 signed rotation shifts
and the propagated local errors in both orders. In the `(1,0,0)`
case, ideal coefficient one is 459, while sequential and fused
give 486 and 445 modulo 697. The same-key noisy mismatch rules out
an unconditional ciphertext or phase equality. With two live bits
the ideal law already fails. Starting from 1 with shifts +1 and +3,
sequential gives `X^4` and the proposed sum gives `X+X^3−1`.
[Exact implementation](../../experiments/block_selector_fusion.py)

Under the conditional row-error bound `||ε||∞≤19`, each contraction
has prelower error at most `512(Q−1)·19` at one coefficient.
The fused sum uses up to six times that allowance because every
`M_i−I` acts with norm at most two. The centered R correction is
bounded by `33(R−1)/2` under the signed weight-32 receiver. The
exact integer ceilings are 5,013,783,183,906 phase units for
three sequential updates and 10,027,566,367,734 for the fused block.
Summing along the 229 norm-preserving ideal shifts from an exact
starting monomial gives whole-rotor ceilings of 1,148,156,349,114,474
and 2,296,312,698,211,086. The second exceeds the existing pre-chart
carrier threshold `floor(P/2)=2,251,799,813,881,856`. A ceiling above
the threshold gives no failure witness. These coarse ceilings also
leave the post-chart B228 `|η|≤P/6` guard unresolved. The candidate
must be measured at the original guard and full paired consumer gate.

## Work and physically allocated geometry

Counts below are per active triple per physical strand. Pointwise
rows are per coefficient index. The sequential comparison uses
the original 12 limb transforms for each of three selectors.
In the fused path two input components each use two inverse q/P
transforms and one forward R transform. Two output components each
use one inverse R transform and two forward q/P transforms.

| Operation | Sequential | Fused |
| --- | ---: | ---: |
| Limb transforms | 36 | 12 |
| Gadget Montgomery products | 36 | 36 |
| Monomial Montgomery products | 12 | 18 |
| Lowering scalar products | 12 | 4 |
| Counted pointwise products | 60 | 58 |
| Residue adds and subtracts | 54 | 62 |

For the fused adds, count 18 in the gadget products, 36 in the
zero-initialized scatter accumulation, four in lowering and four
in the final addition. This excludes raw-bank clearing stores.
An oriented first write might remove six scatter operations if a
later implementation tracks the public sign and compensates after
the odd-R centered lowering. The counted path uses zero initialization.
Neither column includes the nonlinearity of centered lift arithmetic,
NTT butterflies, data movement, or key and monomial preparation.

Across 229 triples and 32 strands this changes the model from
263,808 to **87,936** limb transforms per protected address. It
changes transformed prime-coefficient visits from 135,069,696 to
45,023,232, and the counted pointwise products from 225,116,160 to
217,612,288. The same **21,984** raw gadget contractions and actual
33,888,336 B binary selector bank remain. Including the existing
auxiliary donor keys keeps the serialized bank at 37,838,752 B.
This is the original all-nonzero B220 mask schedule, which both
archived native examples followed. [Archived B220 runs](../../benchmarks/batch-220-protected-carrier-native.json)

With separate raw sums and both ordinary state modules, the
source-major plan requires `32×2×3×512×8=786,432 B` for the
additional qPR sum bank. It removes the standalone qP shifted
difference pair, giving 819,200 B of explicit local scratch including
the raw bank, against 49,152 B for the original explicit buffers.
Both exclude the ordinary modules, shared basis-extender pools,
keys and public monomials. A full 1,024-polynomial monomial table
extends from qP to qPR and grows from 8,388,608 B to 12,582,912 B
of coefficients. Streamed or cached alternatives need explicit
preparation charges. These allocations describe a proposed source
schedule. There is no loaded-memory or process peak measurement.

## Decision and reproduction

Lee, Min, Seo and Song established the block-binary blind-rotation
optimization, with one external product of an aggregate row in
Algorithm 2. The pinned tfhe-go `blindRotateBlockTo` already
decomposes once, sums transformed `X^a−1` contributions, and applies
output transforms once. BatchBoot also combines multi-bit CMux
with transform-domain reuse, using extra indicator combinations
for unrestricted pairs. B230 applies the existing one-hot method
to B220's exact qPR rows and explicit centered R quotient. The
benefit identified is implementation work under the existing key
bank. It creates no new security claim or general packing result.
[Block Binary Keys](https://eprint.iacr.org/2023/958) ·
[Pinned block blind rotation](https://github.com/sp301415/tfhe-go/blob/1aaad14d98de/tfhe/bootstrap.go#L268-L318) ·
[BatchBoot, §4.1 and Algorithm 2](https://www.usenix.org/system/files/conference/usenixsecurity26/sec26_prepub_li-zhihao.pdf)

Premixing the three embedded key entries at logical degree 16,384
is a faithful alternative. The fixed q/P/R primes admit that order.
The small oracle verifies that premixing the key rows and applying
one wide contraction produces identical raw coefficients to the
source-major scheme for all four legal patterns. It therefore has
the same centered lowering and local error in the model. A concrete
wide implementation would need to price per-address shifted-key
mixing and wider transforms. The work result above compares the
32-strand implementation with its existing sequential path.
[Native prime root capacity](229-packed-selector.md)

The decisive next test forks the same original protected Q/K
input and B220 bank into sequential and fused donor rotors. Run
both through the existing B228 guard, protected direct carry,
one fused Trace, retained F13 value, and all 64 active plus 448
padded output residues before and after relin. Measure every
changed raw-error seam and actual scratch outside the timer. That
same-boundary test can qualify the new ordering or expose its first
precision failure. It leaves the complete B168-scale workload and
the cumulative bank-size issue separate. [B228 vector gate](228-fused-constant-projection.md)

The oracle and replay ran under CPython 3.12.12 on macOS ARM64.
No new encrypted experiment, Go build, Lean claim or hosted
verification was performed for this screen.

```sh
python3.12 -B -m experiments.block_selector_fusion --verify
```
