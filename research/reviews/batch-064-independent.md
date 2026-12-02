# Batch 064 independent review

The integer carry guard returns the exact centered target residue on all
16 midpoint cases and 8,192 pseudorandom cases. The stock Lattigo path
disagrees on seven midpoint cases. The guard invokes its bigint carry
in 15 of the midpoint cases and none of the pseudorandom cases. I
independently reproduced the arithmetic and fixtures from the archived
receipt. This establishes a bounded correctness improvement for a public
three-limb coefficient conversion. The FFN experiment remains closed.
[Frozen specification](../batches/064-reciprocal-crt-carry.md) ·
[Native CPU receipt](../../benchmarks/batch-064-reciprocal-crt-m1max.json)

## Word arithmetic and centered convention

Set `S=2^64` and `Rᵢ=floor(S²/qᵢ)`. For each normalized canonical
`yᵢ∈[0,qᵢ)`, the implementation computes
`aᵢ=yᵢ·high64(Rᵢ)+high64(yᵢ·low64(Rᵢ))`. This is the exact integer
`floor(yᵢRᵢ/S)`. Also `aᵢ≤S yᵢ/qᵢ<S`, so neither the 64-bit multiply
nor its addition silently overflows. Since `0≤S²/qᵢ−Rᵢ<1` and `yᵢ<S`,
the directed error from both truncations is less than two. Summation of
three such terms yields `A≤S·v<A+6` for the true normalized rational
sum v. `bits.Add64` tracks this sum with high word k and low word r.
Its high word is at most two. The test `r≤MaxUint64−5` is exactly
`r+6≤S` without computing the possibly overflowing addition. Equality
is safe because the upper endpoint of the true sum's interval is open.
Outside the guard, the bigint carry uses the exact numerator
`Σ yᵢ(Q/qᵢ)` divided by Q.
[Guarded implementation](../../experiments/quantized/reciprocal_crt_test.go) ·
[Pinned Go multiplication and addition](https://github.com/golang/go/blob/go1.25.2/src/math/bits/bits.go)

For distinct odd source primes, the converter first adds `floor(Q/2)`
in each limb. The normalized CRT sum minus its recovered carry times Q
is the shifted canonical representative. The converter subtracts the
half shift modulo the target. The retained representatives are therefore
`[−(Q−1)/2,(Q−1)/2]`, including the positive endpoint. The shifted input
at `floor(Q/2)+1` is zero, giving the only midpoint case with no fallback.
The exact fallback is necessary for the guarded estimate at these data.
In seven cases above that point the estimated high word is one less
than the exact carry. For the accepted canonical inputs, modular add
and subtract remain in word range because their modulus is below
`2^63`. The `bits.Div64` calls are safe even with a multiplier drawn
from a larger source limb: their other factor is reduced modulo the
target, so the high word of the product is below that target.
[Independent mixed-radix reference](../../experiments/quantized/reciprocal_crt_test.go) ·
[Pinned centered conversion](https://github.com/tuneinsight/lattigo/blob/v6.2.0/ring/basis_extension.go#L177)

An independent fixture at the included guard boundary is the canonical
input `713623844797889725732670948374664391946765658`. Its approximate
low word is exactly `S−6`. The high word and exact carry are both zero,
and the target residue is `1011648078921079541`. This integer fixture
was checked separately from the 16 native observations.

Both Lean statements match the frozen scalar interfaces. The first
proves the directed component enclosure conditional on the reciprocal
and product-floor equations. The second proves the guarded quotient
including its inclusive boundary. I imported the compiled module with
the pinned Lean toolchain and checked both declarations with
`#print axioms`. They depend only on `propext`, `Classical.choice` and
`Quot.sound`. The scalar proofs do not interpret Go word operations.
The word bounds above and the independent executable arithmetic supply
that correspondence. Substitution in an NTT-based evaluator, including
normalization of lazy input residues, remains untested.
[Lean statements](../../Mollu/ReciprocalCRT.lean)

## Independent reproduction

The source Q product is `1427247689595779452084311915043193170176901121`.
Its remainder at the target `1152921504606830593` is `674479202232118071`.
At `x=floor(Q/2)`, the independent integer target is
`337239601116059035`. The stock target is `815681903490771557`, the
integer result minus Q modulo the target. I reproduced that same shift
in the seven stock mismatches using binary64 summation and exact CRT
arithmetic. The saved code's SHA-256 is
`de90217edda550f56e3525686fc6007f808420297be3af00df766d03cb85b9aa`.
The receipt's SHA-256 is
`f6cb2c304fdb3c99691bfb36afd7411dd380fe4638f95821b02c93d2c6604f4e`.
The receipt records Go 1.25.2, Darwin ARM64 and Lattigo 6.2.0. It
has no source or executable digest of its own. I reviewed the source
and raw run and did not rerun the Go test.
[Raw midpoint rows](../../benchmarks/batch-064-reciprocal-crt-m1max.json)

I reproduced all 8,192 source vectors in Python from the pinned Go PCG
state update, DXSM output and unsigned range reduction, using seed pair
`(64019,35)`. The SHA-256 of the contiguous big-endian 64-bit words is
`bef2d0782d9f09b2c7021ad1ea6628447cd635e47655d7c08c6c76277a6799e6`.
Every guarded result equaled an independently reconstructed mixed-radix
representative. The reproduced random counts were zero stock mismatches
and zero fallbacks. These are synthetic inputs at one public basis and
do not estimate the rate of either event in a live computation.
[Go 1.25.2 PCG source](https://github.com/golang/go/blob/go1.25.2/src/math/rand/v2/pcg.go) ·
[Pinned unsigned range reduction](https://github.com/golang/go/blob/go1.25.2/src/math/rand/v2/rand.go#L81)

CRT carry estimation, fixed-point approximations, redundant-modulus
correction, and exact integer base conversion are established approaches.
Qu and Xu's integer-only basis conversion using near-power-of-two primes
is a direct comparator for this profile. The evidence here supports the
three-limb correctness intervention. Runtime, application-level precision
and leakage from the residue-dependent fallback require separate evidence.
[Shenoy–Kumaresan](https://digitalcommons.uri.edu/ele_facpubs/710/) ·
[Halevi–Polyakov–Shoup](https://eprint.iacr.org/2018/117) ·
[Qu–Xu](https://eprint.iacr.org/2024/417)

```sh
mollu_root="$PWD"
mkdir -p "$mollu_root/.check/b064-review"
(
  cd experiments/quantized
  GOMAXPROCS=2 MOLLU_RECIPROCAL_CRT_RECEIPT="$mollu_root/.check/b064-review/replay.json" \
    go test -mod=readonly -p=1 -count=1 -v -run '^TestBatch064ReciprocalCRTBoundary$'
)
```
