# Batch 103 paid cubic return into the ordinary CKKS successor

Frozen on 2026-12-03 KST at `1b6d2f2` before implementing the
exact replay. Start from 32 TLWEs of dimension 1,024, one per
head and cubic lane. Use the four Batch 097 torus shifts and
the same signed, lane-weighted numeric contract as Batch 099.
Each sample's normalized real phase is
`φ = center_M(b + Σ a_i s_i)/M`, with `M=2^64`.
The target is one ordinary degree-32768 CKKS ciphertext
at Q14 and scale `2^34`, with the 32 values repeated in
`r = head + 8·lane` order. The existing gap-power and value
products use the retained gap. The entire return must remain
encrypted after the switching material is generated.
[Cubic lookup](097-interleaved-cubic-lookup.md) ·
[Joint numerical budget](099-cubic-joint-noise.md) ·
[Earlier affine carry obstruction](096-torus-carry-return.md)

## Frozen scope

1. Compare a rectangular BSGS partial decryption modeled on the
   pinned OpenFHE implementation with a transposed column fold
   in the ordinary CKKS slot ring. The latter publishes
   encryptions of secret chunks tiled across 32 output rows.
   Verify both linear maps exactly on signed examples and
   enumerate the existing one-P key union with the actual
   ingress caps. Charge unseeded expanded material uniformly.
   The final double-angle polynomial or alternate periodic
   approximation retains its own cost and accuracy conditions.
2. Price native dedicated rotations and the bounded-memory
   alternative using only the existing stride-32 rotation at an
   upgraded prefix. Count encrypted secret publications,
   plaintext products, key-switch invocations and level charges
   separately. Allow delaying the first relinearization by one
   rescale as an optimistic additional cost row. Test higher
   starting prefixes only as geometry, with no assertion of
   an available security-matched modulus chain.
3. Verify the signed lift and proportional map, the scalar
   phase-only degree obstruction after the paid linear stage,
   and a sharper sparse-secret witness. Calculate a separate
   independent-mask carry distribution as a screening model.
   The archived Phase words alone do not reveal the carried
   lift in an actual encrypted sample.
4. Keep low-domain LWE key switching, small-ring repacking,
   and direct coefficient-domain contraction separate from
   an ordinary real-slot return. Expose every added secret
   encryption, raw key family and unclosed stage before
   declaring any candidate viable. This is an exact numerical
   and structural cost screen and a basis for a real backend
   experiment. It does not publish a new security claim.

The existing CKKS control uses one evaluation-key decomposition
row per active Q limb with one P limb. Use
`2N(L+1)(L+2)` words per fresh native rotation or
relinearization key at level L, and `2N(L+1)` words per
degree-one packed secret ciphertext. Byte cost means eight bytes
per word, with no headers, prepared plaintexts or allocator
state. Rotation applications are priced using the active
prefix in the same words as the Batch 095 proxy. They do not
stand in for CPU time or measured memory traffic.

Use a top-level Q20 secret encryption, one scale-preserving
plaintext-product depth (to Q19), and the resulting five
available degree-doubling layers to Q14. Price a periodic
degree obstruction on both clipped intercept phases ±1/4 for
arbitrary centered masks, and a separate tail surrogate for
mutually independent uniform mask coordinates. The cumulative
numeric margin is obtained from the exact Batch 099 clear
bound and its prospective two-digit projected lane budget.

Batch 102 subsequently supplied trusted per-lane signed
carry integers for the fresh degree-1,024 executions. The
archival test uses those records without publishing key or
mask coordinates. For the actual witness retain only probes
that meet the frozen ten-step address envelope and all four
prospective Batch 099 lane budgets. Sort their reconstructed
lifted inputs and count strict alternating phase signs.
Within-draw witnesses allow a common scalar decoder for all
four lanes. The separate pooled lane-zero witness allows lane
specificity but assumes one public polynomial across draws.
Output error must be smaller than the least absolute phase
among the witness points for either sign test to apply.
[Fresh masked return inputs](102-categorical-cubic-holdout.md)

Partial encrypted decryption and periodic recovery are known
from CHIMERA and PEGASUS. The pinned OpenFHE code uses a
rectangular transform with secret tiling, BSGS and a fold for
wide matrices. HERMES uses module packing and HalfBTS, so its
packing result alone is not the high-level real ciphertext
handoff. The resource comparison here fixes the cubic
application's layout, degree and reuse budget.
[CHIMERA §4.1](https://eprint.iacr.org/2018/758.pdf#page=24) ·
[PEGASUS](https://eprint.iacr.org/2020/1606) ·
[OpenFHE v1.4.2 return](https://github.com/openfheorg/openfhe-development/blob/v1.4.2/src/pke/lib/scheme/ckksrns/ckksrns-schemeswitching.cpp#L1342-L1500) ·
[HERMES §5.1](https://eprint.iacr.org/2023/1244.pdf#page=25)

## The priced affine stage

In the degree-32,768 CKKS ring, put row `r` in slot
`r+32·j`. Let `w≤512` be the number of secret coordinates
in a tiled chunk. Publish `1024/w` encryptions of vectors
`S_t[r+32j]=s[t w +(j mod w)]`. Multiply each by the
corresponding public mask vector, add the results, rescale
once, then use the strides `32,64,…,16w` to fold across
`j`. Add each centered public body in the matching slot.
This computes the 32 rows of the *lifted* phase divided by M.
Doubling uses `log₂ w` distinct rotations if they are
available. Using only the existing stride-32 rotation
composes exactly `w−1` applications in this schedule. The
replay checks all power-of-two chunk lengths from 2 to 512.

The rectangular control publishes one encrypted 1,024-word
secret tiled contiguously across the same slots. Its
`δ` diagonal, for `0≤δ<32`, puts
`A[i mod 32,(i+δ) mod 1,024]` at slot `i` and multiplies
it with `Rot(δ,S)`. The sum over `δ` followed by the
stride-32 fold recovers every row. Factoring `δ=jB+i` into
the BSGS rotations requires pre-rotating diagonal masks by
`−jB`. The replay enumerates the raw key union over all
32 baby widths and verifies the winning integer map on the
same inputs as the transposed fold. Its price permits moving
the final wide fold below the affine rescale, which is more
favorable than placing all rotations at Q20. This is an exact
reordering of the ideal linear map. Its CKKS precision is
unmeasured.

| Affine schedule from Q20 to Q19 | New raw MiB before periodic relin | With at-level periodic relin | Rotation calls |
| --- | ---: | ---: | ---: |
| Rectangular BSGS, width 4 | 2,911.5 | 2,950.5 | 15 |
| Transposed, 2 chunks, dedicated fold keys | 1,758 | 1,797 | 9 |
| Transposed, 8 chunks, reuse stride 32 | 141 | 180 | 127 |
| Transposed, 4 chunks, reuse stride 32 | 99 | 138 | 255 |

The allowance for both bridges is 179.75 MiB at two torus
digits and 154.125 MiB at three. It follows from the archived
native caps, the higher retained gap-power caps and the known
raw torus banks. The observed two-digit serialization is
51.25 MiB plus 40 bytes. A single new Q19 native rotation
already adds 210 MiB. Reusing stride 32 pays only the difference
from its retained Q16 cap. Deferring the first periodic relin
to Q18 reduces the eight-chunk price to 160 MiB. That case
still charges 3,495,690,240 rotation gadget words before
periodic recovery or the other bridge, versus 247,595,008
modeled words for the complete odd-degree CKKS gate and value
product. These counts do not determine CPU time. At an imagined
Q22 top, two real chunks and the single high stride already cost
183 MiB with the deferred first relin. The Q21 and higher top
prefixes are budget counterfactuals outside the archived chain.
[Model, key unions, and integer replay](../../benchmarks/batch-103-paid-return-screen.json) ·
[Native gate control](095-factored-gap-control.md)

## Phase recovery on actual masked inputs

Write the signed lift as `x=φ+k`. Scaling each centered word
proportionally into Q14 removes `k` modulo Q14 up to
rounding. It encodes the normalized phase at scale Q14.
The real lane gains are `2,2,1/2,1/8`, so the natural
decoded-real scales are Q14 divided by those gains. The gain-two
lanes would be at scale Q14/2, far above `2^34`. Proportional
level drops preserve each scale-to-modulus ratio. Centered
lifting without proportional scaling retains the unit carry.
The two integer words `b=a=M/2−1` with one active mask
coordinate have centered phase `−2` and lift `M−2`.
[Phase and scale model](096-torus-carry-return.md)

Use the five multiplicative layers from the paid linear result
at Q19 to Q14, allowing ordinary scalar polynomial degree at
most 32. For every `|k|≤8`, phases `k±1/4` can be
realized with at most 17 active binary mask coordinates. For
positive `k`, use `2k` centered words all equal to
`M/2−1` and one word equal to `2k`. For negative `k`,
use `−2k` copies of `−M/2`. The body sets the
remaining signed quarter offset. These 34 ordered inputs have
alternating targets requiring 33 roots of a successful
polynomial. Enlarging the carry range to radius 16 requires
degree at least 65 and only 33 active coordinates. Merely
reducing the full-mask binary key to weight at most 16 in
degree 1,024 limits the key space to below `2^116`.
That key-space count does not estimate lattice hardness.

The 1,504 actual adaptive sample carries range from −14 to 16.
Of those, 161 exceed radius seven. Keeping only the Batch 099
ten-step address gate and four lane budgets, the pooled lane-zero
data contain 42 alternating signed target values at the
sufficient normalized return tolerance of `5.897963e-8`.
That forces degree at least 41 for a fixed scalar decoder on
those inputs. A degree-32 decoder also fails the separate subset
of 35 strictly alternating adaptive lane-zero values if its
uniform absolute phase error must be below 0.0220791. This
weaker tolerance makes the finite witness robust to small shifts.
For a common scalar decoder across the four lanes, each adaptive
draw separately requires polynomial degree above 32 at the
declared componentwise budget. This treats the ordinary real
phase as the target. Joint errors that cancel after the learned
projection and decoders using independent encrypted information
remain separate.
[Measured carries](../../benchmarks/batch-102-categorical-cubic-raw.json) ·
[Exact alternating witnesses](../../benchmarks/batch-103-paid-return-screen.json)

For comparison, with fixed binary weight 276 and independent
uniform torus mask coordinates, the modeled probability that one
clipped quarter-phase sample exceeds radius seven is about
0.1184. It is about 0.00123 at radius 15. An inclusion-exclusion
calculation encloses those continuous uniform sums, and coupling
each torus word to its uniform unit cell adds at most
`2h/2^64` to either tail envelope. This auxiliary model gives
no independence or failure-probability statement for actual
bootstrap outputs, rows, or draws.

## Smaller alternatives and first executable gate

The pinned suffix-only torus key switch reduces the sample
dimension from 1,024 to 820 with 3.833 MiB of raw material.
Its default parameter heuristic predicts torus error standard
deviation about `5.82e-4`, far above the sufficient return
budget before any affine evaluation. The standard wide BSGS
geometry also pads 820 back to 1,024. A different low-noise
switch needs suitable security parameters and its own error
analysis. Coefficient-domain contraction can compute the 32
linear forms as selected coefficients of one negacyclic product
with an encrypted secret polynomial. Its unmatched terms or
conversion from coefficients to ordinary slots remain live work.
[Pinned torus key generator](https://github.com/sp301415/tfhe-go/blob/1aaad14d98de/tfhe/bootstrap_keygen.go) ·
[Pinned torus noise heuristic](https://github.com/sp301415/tfhe-go/blob/1aaad14d98de/tfhe/params.go)

The cheapest separate measured gate would transport one 32-row
batch proportionally into the archived 34-bit Q1 and pack at
that single modulus. The binary support bound of 409 gives
normalized component-rounding error at most `1.1933e-8`
before switching. Use an offline generated packing key and
verify the 32 extracted coefficients against ordinary
decryption in a local diagnostic. Such a pilot tests phase
transport. Reaching the deadline at Q14 still requires a
paid scale and modulus raise with CoeffsToSlots and carry
recovery, or a structural replacement for those steps.
The frozen high-prefix packed real return misses both the
cost screen and the polynomial depth screen. No alternate
full return was executed here.

## Reproduction

The standard-library executable uses B089, B094, B095, B097,
B099 and the B102 fixture and raw measurements. It binds
their hashes and recomputes the key unions, sign witnesses,
numeric margin, integer packing, and the auxiliary carry model.

```sh
python3 -m experiments.stories_paid_return_screen \
  --verify benchmarks/batch-103-paid-return-screen.json
```
