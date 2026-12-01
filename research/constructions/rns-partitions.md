# Prefix-optimal RNS grouping under a product cap

See the [Batch 007–009 follow-up](joint-rns-planning.md) for the corrected prior-art scope, the arbitrary-group baseline, all-prefix Go tests and larger CPU measurements.

## Abstract

FHE-011 grew from a measured failure when reducing the auxiliary modulus of sparse CKKS refresh. Instead of using two Q primes in every digit, use short groups for large primes and longer groups for smaller primes. Under a single exact public cap and fixed Q order, the same greedy partition minimizes row count for every active modulus prefix. The design has known CRT switch semantics and a conditional centered-lowering bound. The fixed-order prefix statement has a Lean proof, with an exact finite implementation and a storage model for the measured-size profile.

## Mathematical construction

At active modulus `Q=∏q_i`, partition the consecutive primes into groups with products `Q_G`. Their CRT idempotents `g_G=(Q/Q_G)((Q/Q_G)^{-1} mod Q_G)` equal one on the group's residues and zero on the others. Given coefficient mask `a`, lift each coefficient modulo `Q_G` into its centered representative `D_G`. Then `∑g_G D_G=a mod Q` coefficient by coefficient.

Take an independent destination secret `t`. For each group sample a fresh uniform mask over the polynomial ring at `PQ`, and independent error `η_G`. Publish an affine row under `t` with phase `P g_G s+η_G`. Add digit-weighted rows to `(P b,0)` in the extended ring. The result has phase `P(b+a s)+∑D_G η_G`. This is the existing affine-switch identity applied to the scaled input `(P b, P a)` with gadget `P g_G`. [Lean phase switching](../../Mollu/Phase.lean) · [Frozen construction and proof target](../batches/005-rns-partitions.md)

Exact centered lowering maps a component coefficient `u` to `(u−cent_P(u))/P mod Q`. If `ρ_b,ρ_a` are the two component remainder polynomials, the lowered phase residual is `(∑D_G η_G−ρ_b−ρ_a t)/P` modulo Q, interpreted in a compatible integer lift. Its max coefficient magnitude is bounded by

$$
\sum_G \frac{Q_G}{2P}\lVert\eta_G\rVert_1 + \frac{1+\lVert t\rVert_1}{2}.
$$

This accounts for independent component rounding in a deterministic worst-case form. The centered digit cap controls only the first term. A real RNS implementation may have approximate or uncentered digit lifts with different error bounds and optimizations. The chosen partition changes public sample counts, and secure parameter selection must account for them.

## Optimization and counterexample

Let the public cap be `C=⌊P/4⌋` and assume every prime fits. Extend each group as far as its product permits. After `j−1` steps the greedy endpoint is at least any feasible competitor's endpoint by induction. If the competitor's next endpoint lies beyond the greedy endpoint, its interval from the greedy endpoint onwards is a suffix of a feasible interval. The greedy step can reach it. This comparison implies minimum group count for every prefix at once. For any lower modulus prefix use the intersecting groups, truncating the last group and discarding empty groups. Truncated rows have the correct idempotent restrictions modulo that prefix. The proof assumes fixed order and a uniform cap and prices a row equally at a given modulus level. [Lean endpoint proof](../../Mollu/RNSPartition.lean)

Minimizing row count does not give minimum summed digit widths. For the ordered primes `(7,5,3)` at cap 38, both partitions use two rows. Greedy yields products 35 and 3. Splitting before the 5 yields 7 and 15 and a smaller sum. The per-group convolution errors, basis changes, prefix traffic and level-specific row use may choose other partitions. Reordering the ciphertext chain changes which primes each application rescale removes.

## Exact comparison and projected costs

The exact prototype tests a four-coefficient negacyclic ring with `Q=17·19·23·29`, `P=1361` and secret and error coefficients independently sampled from `{−1,0,1}`. In 64 trials the three CRT groups `(323,23,29)` give the exact stated extended phase and lowered coefficient errors within the stated bound, with maximum observed error 1. A separate dynamic program checked all 17 nonempty modulus prefix optima against the greedy result on the measured Q chain. [Python reference](../../experiments/rns_partitions.py) · [Modeled and exact results](../../benchmarks/batch-005-rns-partitions.json)

| Auxiliary basis and grouping | Top-level gadget rows | Key coefficient bytes per complete top-level key | Sum of group products divided by P |
| --- | ---: | ---: | ---: |
| 56 + 56 bits, fixed width two | 9 | 89,653,248 | 0.7813 |
| 42 + 42 bits, fixed width two | 9 | 89,653,248 | about 2.10·10⁸ |
| One 56-bit prime | 17 | 160,432,128 | 4.1250 |
| 42 + 42 bits, unequal contiguous groups | 14 | 139,460,608 | 0.0001834 |

The unequal groups reduce modeled coefficient bytes about 13% relative to single-prime decomposition with the original Q chain. Both comparisons preserve the original ciphertext Q chain and use different auxiliary bases. The column measures key coefficient storage including auxiliary moduli and excludes metadata, scratch and online traffic. Different lift and lowering routines can change how the last column relates to real errors. No timed or encrypted CKKS claim is made for the unequal grouping. This model is a concrete next implementation target.

## Security, prior art and review

The joint independent-target row distribution is covered conditionally by the FHE-007 forward game, with the exact sample count and parameterized error sampler. Same-key relin, Galois selectors and sparse encapsulation still need their own joint KDM profile. The reference fixture is intentionally small and supplies algebraic and numerical evidence only. [Assumptions](../assumptions.json)

Grafting chooses a switch basis to control each group-product ratio and studies row count at each modulus for a fixed-alpha chain with a top sprout. It co-designs the modulus chain and scaling operations. The present partition keeps Q and level semantics fixed, uses a general heterogeneous product cap and proves the count rule for all prefixes in that model. CRT switching and greedy interval loading are known units. Any novelty of combining these design choices is provisional. The independent reviewer confirmed the endpoint induction, the overlap and the requirement to charge actual basis lifting, lowering and related-key exposure. [Grafting revised manuscript, §§2.3.4, 3.2 and Alg. 4](https://opencryptology.org/2024/1014/versions/20260907T011756Z.pdf) · [Independent review](../reviews/batch-002-006.md)

## Mixed-radix lift for two-prime groups

For odd q₀,q₁, write the canonical lift as x=r₀+q₀k with k=(r₁−r₀)q₀⁻¹ mod q₁. The centered lift subtracts Q_G=q₀q₁ exactly when k>(q₁−1)/2 or when k=(q₁−1)/2 and r₀>(q₀−1)/2. This lexicographic test follows by expanding (Q_G−1)/2 in the same mixed radix. Reducing x or x−Q_G in a complement modulus can use a short exact integer calculation. Centering is a stronger condition than CRT consistency. Two valid lifts separated by Q_G give the same intended switched signal, while the switch error changes by a multiple of Q_G η_G before lowering. This is why exact-lift regression checks exercise the centered midpoint, in addition to ordinary decoded decryption. [Frozen exact model](../batches/005-rns-partitions.md)

## Batch 006 · Executable RNS switch

The next batch implemented the grouped switch with the full 17-prime Q chain and both measured auxiliary bases in Lattigo ring types. The setup uses independent fixed-weight ternary source and destination secrets, fresh uniform masks and independent truncated-Gaussian row errors. The exact switch uses a two-word centered lift and exact lowering, with a complete RNS representation and NTT-domain external products. It reuses scratch between calls. The code compares with singleton grouping in the same exact kernel and with Lattigo's native one-56-bit key switch under the same source/destination secret pair and input. Changing auxiliary basis changes the full security profile. [Go executable](../../experiments/ckks/grouped_switch_test.go) · [Raw CPU samples](../../benchmarks/batch-006-grouped-switch-m1-max.txt)

Across three independent setups with five top-level ciphertexts each at N=256, the maximum incremental centered coefficient errors for grouped, same-P singleton and native one-56 were 11, 13 and 94 respectively. Each output phase was checked across all 17 Q limbs. The exact kernel passed the deterministic bound using the realized row error norms. These are top-level affine phases at fixed Q. The test has no CKKS refresh, approximate slot error certificate or equivalent deployment security.

| Path at N=1024 | Gadget rows | Digit forward NTT limbs | Key bytes | Median CPU ms |
| --- | ---: | ---: | ---: | ---: |
| Exact same-P singleton | 17 | 323 | 5,292,032 coefficient bytes | 3.884 |
| Exact two-42 unequal | 14 | 266 | 4,358,144 coefficient bytes | 3.500 |
| Native one-56 | 17 | — | 5,019,232 serialized bytes | 3.128 |

The upper two rows compare the same exact lowering and loop at an unchanged P. Grouping removes three rows and 57 digit forward NTT limbs there, with a 9.9% lower median. Native one-56 remains faster in this experiment. Its modeled payload is 5,013,504 coefficient bytes before codec metadata. The tests benchmark three separately timed Go sample means per path, with keys, ciphertext and scratch setup outside measurement. Allocations are recorded separately. End-to-end comparisons at a security-reviewed ring size require the actual key-dependent game and numerical budget.

The fixed centered midpoint of the first two-prime digit gives a native extension value different from the exact centered lift by a multiple of Q_G in the integer representative. P lowering also chooses a different value for selected midpoints than the integer-model remainder. The exact prototype passes targeted all-limb checks against a big-integer reference. Basis-extension congruence can preserve the message term while changing the switching residual. These witnesses therefore limit direct reuse of the exact centered bound with native routines. They establish a rounding and representation difference in this fixture.

Reproduce the phase checks and CPU kernel runs on the pinned Go module.

~~~sh
cd experiments/ckks
GOMAXPROCS=2 go test -run '^TestUnequalGroupedSwitch$' \
  -bench '^BenchmarkUnequalGroupedSwitch$' -count=3 -benchtime=100ms -cpu=2 -benchmem -v
~~~

The experiment closes the standalone RNS encoding and propagation feasibility test. Its exact kernel needs faster transforms, better centered lifting or a workload that values resident key storage enough to accept slower switching. It also needs a full modulus-prefix implementation before integration with the graph planner. [Next checkpoint](../continuation.md)
