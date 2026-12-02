# Batch 065 independent review

I independently checked the two carry intervals, the signed two-limb branch
and the target basis of the pinned BGV evaluator. The exact arithmetic
survives the edge cases below. The benchmark measures a coefficient
conversion within one tensor prelift. The failed encrypted fourth-power
and FFN profile from Batch 060 remains a separate result.
[Frozen specification](../batches/065-adaptive-integer-extension.md) ·
[Batch 060 experiment](../decisions/batch-060.md)

## Carry and boundary cases

For each canonical normalized word `y_i`, the coarse error measured
in `S=2^64` units is `y_i(S−q_i w_i)/q_i`. The realized defects
`S−q_i w_i` are 1,006,628,864, 18,790,449,152 and 20,401,061,888,
with sum 40,198,139,904. Each interval is open above. Equality at
the coarse guard therefore still selects the old integer carry.
The same reasoning applies when the reciprocal estimate's low word
is `S−6`.

If the reciprocal guard fails, `z=Z−(k+1)Q` satisfies
`Q(r−S) ≤ Sz < Q(r+6−S)`. This gives `|z|<6Q/S`.
For two retained source primes `u<v`, the omitted prime satisfies
`12q_omitted≤S`. The canonical two-digit reconstruction
of `z` modulo `uv` is `a_u+u((a_v−a_u)u^(−1) mod v)`.
With `a_u<v`, the subtraction can be repaired by adding `v` once
when needed. The digits recover the sign of the strict centered lift
by comparison with `(uv−1)/2` in mixed radix. The split distinguishes
the two carries even when an input sits on the actual centered
conversion boundary.

I exhausted all 130,057 canonical inputs of five small coprime triples.
The shift guard handled 108,326, including 1,373 inclusive equalities.
The reciprocal guard encountered 86 inclusive equalities. The final
sign recovery checked 354 negative and 85 nonnegative instances.
Each result agreed with exact integer division of `Z` by `Q`, and
every recovered signed lift agreed with the actual `Z−(k+1)Q`.

At the full-size basis I additionally checked both inclusive guards.
The Batch 064 reciprocal fixture has lower word `S−6`.
For coarse equality, choose normalized digits
`(q_0−2^51,q_1−2^47,q_2−2^47)`. The input's canonical
integer is `713623844000873585292021228699015998915674114`,
with ordered residues
`[1588836382854410,475985889030091,85873602981953]`.
This checks `r+B=S`, carry one, and exact target residue
`964176140311512967` at the Batch 064 target prime. The 16 full-size
midpoint neighbors yield eight negative and seven positive
two-limb recoveries. The all-zero shifted residue passes both guards.
[Batch 064 reference](batch-064-independent.md)

## Pinned implementation boundary

The pinned parameter constructor chooses downstream primes
`2^61+1−k·2N`. At level two it needs three target limbs, the
ceiling of `(150+13)/61`. A separate integer primality scan
found `k=23,35,61`. Those offsets give the three
ordered primes `2305843009213317121,2305843009213120513,2305843009212694529`.
The single Batch 064 target is a different shape.
[Parameter constructor](https://github.com/tuneinsight/lattigo/blob/v6.2.0/schemes/bgv/params.go#L98) ·
[Active level calculation](https://github.com/tuneinsight/lattigo/blob/v6.2.0/schemes/bgv/evaluator.go#L44) ·
[Downstream prime generator](https://github.com/tuneinsight/lattigo/blob/v6.2.0/ring/primes.go#L126)

`modUpAndNTT` calls `RingQ.INTT` on each component and supplies
canonical coefficient residues to the stock extension. For the standard
ring this inverse transform ends in canonical `MRed` products.
The consumer applies the target-ring `NTTLazy` to the extension.
The separate quantization stage has `INTTLazy`, a forward modulus
down operation, and a reverse lift originating in the approximately
61-bit target basis. Those callsites have different input contracts or
limb geometry and remain outside the benchmark.
[Prelift](https://github.com/tuneinsight/lattigo/blob/v6.2.0/schemes/bgv/evaluator.go#L990) ·
[Inverse NTT](https://github.com/tuneinsight/lattigo/blob/v6.2.0/ring/ntt.go#L185) ·
[Quantization](https://github.com/tuneinsight/lattigo/blob/v6.2.0/schemes/bgv/evaluator.go#L1052)

Stock extends eight coefficients together, sums each target's products in
128 bits, then performs one lazy Montgomery reduction. It also runs
separate source and target shift passes. For all exercised primes the
product sum is strictly below `p·sum(q_i)<pS`, because each
Montgomery multiplier is reduced modulo that target. The new dot
product can share this strategy. Timing against the fused binary64
path attributes any difference remaining after the shift and memory
pass changes. Fixed-work mixed radix supplies a fully exact comparison.
[Stock centered extension](https://github.com/tuneinsight/lattigo/blob/v6.2.0/ring/basis_extension.go#L177) ·
[Stock accumulator](https://github.com/tuneinsight/lattigo/blob/v6.2.0/ring/basis_extension.go#L597)

## Prior art and exposure

Qu and Xu §3.1 replace the small primes with a common near-power-of-two
denominator to estimate a centered carry by additions and comparisons.
Their Theorem 1 bounds correctness probability under a uniformity
assumption on the approximate sum and permits a unit error. The tested
shift filter uses separate exponents, a directed guard and exact
refinement. These distinctions identify the experimental arithmetic
and its input contract. They establish no general novelty or
constant-time property. Halevi, Polyakov and Shoup separately treat
residue-only basis extension and scaling for BFV.
[Qu–Xu §§3.1–3.3](https://eprint.iacr.org/2024/417.pdf#page=7) ·
[Halevi–Polyakov–Shoup](https://eprint.iacr.org/2018/117)

On independent uniform synthetic CRT limbs, ambiguity of a filter
of width `B` implies that the canonical shifted integer lies within
distance `BQ/S` of zero modulo `Q`. This follows because it is
`Z mod Q` and the failed guard puts `Z` within that distance
of the next estimated carry threshold. The occurrence rate on a live
model remains unmeasured. Branches depend on source residues, so a
constant-time implementation and any additional execution-metadata
exposure remain separate questions.

## Measurement audit

I recomputed paired wall-time ratios from ten blocks with distinct seeded
inputs in each shape and cohort. Every case uses the same polynomial
for all five paths, 96 serial conversions per timed sample, and two
disjoint warmup polynomials. Each path occupies each position twice
across the ten timed blocks. The two target shapes reuse the same source
polynomials. This gives 48 case-input pairs including warmups. Each
exact arm's output digest agrees with the integer reference in every
pair. The duration, repetitions, and memory counters describe conversion
with prepared constants and reusable output arrays. Reference work and
output comparisons run outside the timing span.
[Raw timing](../../benchmarks/batch-065-adaptive-extension-m1max.json) ·
[Runner](../../experiments/quantized/adaptive_extension_timing_test.go)

| Targets and cohort | Native median | Shift/refine median | Paired shift/refine over native | Paired shift/refine over fused float | Paired mixed radix over native |
| --- | ---: | ---: | ---: | ---: | ---: |
| One, uniform | 69.083 µs | 113.007 µs | 1.632183 | 1.061360 | 2.346424 |
| Three, uniform | 116.984 µs | 271.997 µs | 2.313627 | 1.023069 | 2.601228 |
| One, midpoint | 69.146 µs | 185.682 µs | 2.678365 | 2.273872 | 1.537799 |
| Three, midpoint | 117.418 µs | 334.713 µs | 2.848746 | 2.211630 | 1.331425 |

All three exact paths lose every paired observation against stock in both
uniform shapes. Shift/refine is the fastest exact uniform path by paired
median against stock. Its ratios against reciprocal are below one in the
paired medians. Neither executes a refinement on these uniform inputs.
The midpoint and inclusive-edge cases check required exact behavior on
purpose-built inputs. In the ten timed midpoint blocks, the shift and
reciprocal filters each report 76,891 recoveries from 81,920 coefficients.
Stock and fused binary64 agree on their output digests and on 35,867
incorrect single-target residues and 107,601 incorrect three-target
residues in those samples. Fixed-work mixed radix is the fastest
exact path on those midpoint cohorts. The stock and fused-float
timings there describe approximate controls.

The shift/refine and mixed-radix paths recorded zero allocated bytes in
every timed sample. The ordinary native samples allocated 63,744–64,064
bytes per 96 calls for one target and 85,568 for three. A whole-process
peak of 21,446,656 bytes spans all paths and reference work. The allocation
advantage does not meet the frozen latency gate, which requires a paired
median at least 5% faster than stock and favorable direction in eight
of ten uniform blocks. I agree with closing this implementation as a
performance candidate and keeping the exact arithmetic evidence.

To scope the loss, I inspected the measured ARM64 executable with
`go tool objdump`. Native `ModUpExact` calls the target `multSum`
once per eight coefficients. The candidate's `apply` calls `dot`
for every coefficient and target. This yields 24,576 separate target
calls per polynomial for the three-target candidate versus 3,072
native `multSum` calls. The scalar fused-float comparison shares
the new loop and also loses to native on both ordinary shapes.
The result concerns these Go kernels. It leaves the cost of a
matched batched target accumulator and arithmetic-level speedup open.
[Source](../../experiments/quantized/adaptive_extension_test.go) ·
[Pinned native loop](https://github.com/tuneinsight/lattigo/blob/v6.2.0/ring/basis_extension.go#L282)

The source digest, retained executable digest, execution UUID, PID,
exit status and raw timing SHA agree with the process receipt.
I reproduced the source digest from the six declared files and the
executable digest from the retained test binary. The process sampler
brackets the run and records seven active observations approximately
0.53 seconds apart. There was no cooperative reservation. The
samples report XprotectService, loginwindow and launchd above the
10% threshold while the test ran. This is diagnostic local timing.
I replayed the archived receipts and did not collect another sample.
[Process observations](../../benchmarks/batch-065-adaptive-extension-process.json)

## Proof interfaces

The source declarations match the two frozen integer interfaces. The
shift result proves the per-word inequality given its defect and residue
range. The fallback result derives a shorter centered interval and
invokes the existing uniqueness theorem on the supplied congruence.
The integer quotient proof accepts the zero-sign branch and retains the
strict upper endpoint. These statements carry no word-level Go
refinement, timing inference, or ciphertext error guarantee.
[Lean source](../../Mollu/AdaptiveCarry.lean) ·
[Open-end carry theorem](../../Mollu/ReciprocalCRT.lean)

## Exact replay

```sh
python3 - <<'PY'
from collections import Counter
from math import prod

def check(q, S, inputs):
    Q, u, v = prod(q), min(q), sorted(q)[1]
    i, j = q.index(u), q.index(v)
    weights = [S >> qi.bit_length() for qi in q]
    defect = sum(S - qi * wi for qi, wi in zip(q, weights))
    assert 0 < defect <= S and 12 * (Q // (u * v)) <= S
    inverse = [pow(Q // qi, -1, qi) for qi in q]
    count = Counter()
    for x in inputs:
        ax = [(x + Q // 2) % qi for qi in q]
        ys = [a * inv % qi for a, inv, qi in zip(ax, inverse, q)]
        exact = sum(y * (Q // qi) for qi, y in zip(q, ys))
        rounded = exact // Q
        assert exact % Q - Q // 2 == (x + Q // 2) % Q - Q // 2
        n, r = divmod(sum(y * wi for y, wi in zip(ys, weights)), S)
        assert Q * (S * n + r) <= S * exact < Q * (S * n + r + defect)
        if r + defect <= S:
            assert n == rounded
            count["shift_guard"] += 1
            count["shift_equal"] += r + defect == S
        else:
            count["shift_refine"] += 1
        k, r = divmod(sum(y * (S * S // qi) // S for y, qi in zip(ys, q)), S)
        assert Q * (S * k + r) <= S * exact < Q * (S * k + r + 6)
        if r + 6 <= S:
            assert k == rounded
            count["reciprocal_guard"] += 1
            count["reciprocal_equal"] += r + 6 == S
        else:
            z = exact - (k+1) * Q
            assert 2 * abs(z) < u * v
            high = (ax[j] - ax[i]) * pow(u, -1, v) % v
            canonical = ax[i] + u * high
            signed = canonical if 2 * canonical < u * v else canonical - u * v
            negative = (high, ax[i]) > (v // 2, u // 2)
            assert z == signed and (z < 0) == negative
            assert k + (not negative) == rounded
            count["negative" if negative else "nonnegative"] += 1
    return count

sets = [((3, 5, 7), 128), ((7, 13, 31), 512), ((7, 17, 31), 512),
        ((13, 23, 31), 512), ((29, 31, 127), 2048)]
counts = Counter()
for qs, word in sets:
    counts.update(check(qs, word, range(prod(qs))))
assert sum(prod(qs) for qs, _ in sets) == 130057
assert counts == dict(shift_guard=108326, shift_equal=1373, shift_refine=21731,
                      reciprocal_guard=129618, reciprocal_equal=86,
                      negative=354, nonnegative=85)

q = (4503599627124737, 562949952847873, 562949952798721)
Q = prod(q)
y = (q[0] - (1 << 51), q[1] - (1 << 47), q[2] - (1 << 47))
boundary = (sum(w * (Q // qi) for qi, w in zip(q, y)) - Q // 2) % Q
assert boundary == 713623844000873585292021228699015998915674114
assert boundary < Q // 2 and boundary % 1152921504606830593 == 964176140311512967
neighbors = [Q // 2 + offset for offset in range(-7, 9)]
cases = neighbors + [713623844797889725732670948374664391946765658, boundary]
assert check(q, 1 << 64, cases) == dict(
    shift_refine=16, negative=8, nonnegative=7, reciprocal_guard=3,
    shift_guard=2, shift_equal=1, reciprocal_equal=1)
PY
```
