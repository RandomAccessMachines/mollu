# Joint planning over an existing RNS modulus chain

Batch 007 follows the independent review of FHE-011. The comparison preserves the ordered 17-prime ciphertext chain. It optimizes over actual auxiliary bases and digit groups, includes a lower-prefix workload and compares the result against arbitrary grouping. The companion Go experiment tests transform reuse and exact lifting under the same output contract.

## Prior art and contribution

Kim, Lee, Seo and Song already define RNS gadgets with arbitrary index groups and unequal lengths in §4.1. Their transform-reducing key decomposition is a different, stronger implementation baseline. Seo and Min also optimize arbitrary unequal groups across levels of one CKKS bootstrapping chain with one shared key. Their ILP uses level-weighted squared magnitudes to choose grouping and the auxiliary modulus. Grafting and hierarchical switching supply further precedents for joint modulus/digit selection and level-specific key reuse. There is no priority claim for unequal grouping, choosing P jointly with groups, or reusing rows across prefixes. [KLSS 2023 §4.1](https://eprint.iacr.org/2023/413) · [Seo–Min 2025 §§VII–VIII](https://doi.org/10.1109/ACCESS.2025.3610909) · [Prior-art and parameter review](../literature/rns-joint-planning.md)

The scoped contribution is an exact Pareto reference for a fixed ordered chain and public key-use trace. Its cost vector makes level-specific traffic and modeled resident key bytes explicit. Lean verifies the frontier pruning algorithm and its additive recurrence. The executable optimizer agrees with exhaustive partition enumeration in this finite setting. The empirical contribution is a matched test of a specific exact implementation. The scope leaves general graph scheduling, unmodeled key switching methods and deployment security open.

## From intervals to cost vectors

With q the ordered ciphertext primes, P the auxiliary product and d its number of primes, an edge i→j groups q_i through q_{j−1}. It is feasible when its product is at most floor(P/4). At active prefix ℓ, the group is present if i<ℓ and its modulus is the product over i through min(j,ℓ)−1. Each live group contributes one key row and ℓ+d−(min(j,ℓ)−i) complement forward transforms. Summing over groups yields r(ℓ)(ℓ+d)−ℓ digit transforms. Exact NTT-domain lowering adds the fixed 3ℓ+2d transforms, counting the input inverse transform and both component lowerings. [Frozen definitions](../batches/007-joint-rns-planning.md)

A key is modeled as loaded between its first and last public use and stored at its maximum requested prefix L. Each group surviving L contributes 16N(L+d) bytes. The same row consumes 16N(ℓ+d) logical bytes in a switch at ℓ. Metadata, arena buffers, seed expansion and caching are outside these payload counts. Track a resident-byte coordinate at each time so that adding the same completion cannot reverse dominance. Taking the maximum is monotone at completion. An individual key allocation or full system RSS cannot be inferred from this modeled interval.

The centered digit bound gives Σ_G(Q_{G,ℓ}−1)E/(2P)+(1+‖t‖₁)/2 with a shared cap E on each row error ℓ₁ norm. The optimizer records the first weight as an exact rational, uses each required prefix as a separate coordinate, and accounts for the rounding term separately. This differs from the weighted variance objective in Seo–Min. Slot accuracy and failure probability depend on the actual sampler, scale, encoding and downstream computation. Modulus product within the auxiliary catalog is an objective, not an estimate of attack cost.

At one endpoint, an existing state that dominates the new state still dominates it after adding any common continuation. The executable Lean frontier retains the realized representatives and proves that no minimal cost is removed. Its recurrence covers all incoming edge extensions given coverage at each predecessor. The final Python comparison projects to requested levels and takes the maximum of the resident timeline, then compares auxiliary products and exact error ratios across bases. Frontier sizes can be exponential. [Lean implementation and proofs](../../Mollu/RNSPlanning.lean) · [Python planner](../../experiments/rns_joint.py)

## Independent partition results

An exhaustive oracle checks all 65,536 interval partitions for each of seven actual auxiliary bases, with Q unchanged at N=32768. It compares each feasible cost directly against the planner's additive recurrence. Lean and Python agree on 16 finite frontiers, including the two joint over-basis objectives after exact integer scaling. Twenty independent negacyclic trials each restrict one full evaluation-key bank to all 17 prefixes. All 340 exact phase and lowering checks pass. [Replay](../../experiments/RNSPlanningReplay.lean) · [Machine-readable results](../../benchmarks/batch-007-rns-planner.json)

| P prime sizes, approximate log₂ | log₂(QP) | Feasible contiguous partitions | Minimum contiguous rows | Minimum arbitrary rows |
| --- | ---: | ---: | ---: | ---: |
| 34 + 34 | 850.0002 | 3 | 16 | 15 |
| 35 + 35 | 852.0000 | 5 | 15 | 14 |
| 36 + 36 | 854.0001 | 10 | 14 | 14 |
| 37 + 37 | 856.0003 | 21 | 14 | 14 |
| 38 + 38 | 858.0002 | 21 | 14 | 14 |
| 40 + 40 | 862.0003 | 21 | 14 | 14 |
| 42 + 42 | 866.0003 | 21 | 14 | 14 |

At two 42-bit primes, the greedy cuts after the first seven prime positions are (2,4,6,7). The review's alternative cuts are (1,3,5,7). Both reach 14 rows and use the same top-level key coefficient bytes. The sum of group products divided by P falls from 1.8335055·10⁻⁴ to 6.5100749·10⁻⁵, a 64.49% reduction in the bound's group-weight term. At prefixes 2, 4 and 6 the alternative uses an extra row. At two 36-bit primes, this alternative is still feasible, while the old greedy layout exceeds the cap. Its larger error-weight term is a separate cost.

In the modeled three-switch top-only trace, the two 42-bit-prime plans have the same bytes and transforms, so the alternative's smaller weight wins. In the declared mixed-prefix trace, greedy predicts 157 MiB peak resident key coefficient payload and 750 transforms. The lower-weight alternative predicts 160 MiB and 772 transforms. The interval extension recurrence preserves both choices. Pruning solely on the terminal row count and top-level error weight would drop the more memory-efficient plan for that trace. These are measurements of the exact model, not of backend allocation or latency.

**Stronger modeled baseline.** For these bases even the product of the three smallest Q primes exceeds the cap. Every feasible arbitrary digit is a singleton or a pair, so exact matching enumeration recovers all arbitrary partitions. At two 35-bit primes this achieves 14 rows where contiguous grouping needs 15. Under two 42-bit primes, pairing the three 31-bit primes with the three 35-bit primes gives about 1.1460·10⁻⁵ top weight, below both review layouts. That particular assignment uses more rows at some low prefixes than those contiguous layouts. At two 35-bit primes the best arbitrary 14-row assignment also improves the modulus and top digit weight over the best contiguous 14-row assignment at two 36-bit primes, with identical top-level coefficient bytes. The results contradict any general claim of contiguous Pareto optimality across layouts. They motivate a direct noncontiguous encrypted comparison. [Arbitrary-group sources](../literature/rns-joint-planning.md)

The exact example selector filters the terminal frontier by QP ≤ 2⁸⁶⁸, maximum digit weight 1/5 over demanded prefixes, and a modeled resident cap of 270 MiB for the top-only trace or 160 MiB for mixed-prefix. It then minimizes the auxiliary product, with remaining ties ordered by the declared vector. It picks two 37-bit primes for contiguous top-only and two 35-bit primes for arbitrary top-only. Both families choose two 37-bit primes in the mixed-prefix workload. The QP threshold is an illustrative numerical constraint and carries no concrete security classification.

## Reproduction and limits

~~~sh
python3 -m experiments.rns_joint benchmarks/batch-002-refresh-m1-max.json
python3 -m experiments.rns_joint benchmarks/batch-002-refresh-m1-max.json --lean-input > .check/rns-choices.json
lake env lean --run experiments/RNSPlanningReplay.lean .check/rns-choices.json > .check/rns-replayed.json
python3 -m experiments.rns_joint benchmarks/batch-002-refresh-m1-max.json --check-replay .check/rns-replayed.json
~~~

All bases listed are compatible with N=32768. Ten Q primes in the fixed chain are incompatible with N=65536 because they are not 1 mod 131072. A trial at that larger dimension needs a changed Q chain and its own precision and cost comparison. The portfolio screens stay separate from concrete security for the actual key distribution and any combined relinearization, rotation and encapsulation transcript.

## Executable prefix and transform changes

The kernel reuses each group's limbs of the original input NTT. It inversely transforms the mask once for exact centered lifting into the complement. For lowering it inversely transforms P only, lifts its centered remainder to Q, transforms that remainder, and subtracts it from the unchanged Q accumulator in the NTT domain before scaling by P⁻¹. Exact division and modular mixed-radix lifting are both available in the experiment.

For each basis, Go truncates one shared top-level row bank across all 17 active Q prefixes. At N=256 the exact reference and optimized modes agree bit for bit, including partially retained digits and explicit centered boundary checks. All tested outputs preserve level, scale, phase semantics and the declared exact bound. This is differential testing at the pinned arithmetic interface. [Go implementation and tests](../../experiments/ckks/grouped_prefix_test.go)

The N=32768 campaign keeps the full Q chain, level 16 in and out, 32 complex slots and scale 2³¹. It uses independent fixed-weight ternary source and destination keys (H=16384), Gaussian errors with σ=3.2 and truncation at 19.2, and five paired input/timing trials. The two-42 and two-37 comparisons share all 23 published rows between exact strategies within each profile, holding QP, ciphertext, row bank and keys constant. Timings cover one evaluation after key generation and setup. The 125 raw records include rotated case order, elapsed time and Go allocation counters. [Raw timings and parameters](../../benchmarks/batch-007-kernels-m1-max.json)

| Exact optimized policy | Two 42-bit auxiliary primes | Two 37-bit auxiliary primes | Active coefficient bytes |
| --- | ---: | ---: | ---: |
| Singleton, division + transform reuse | 173.729 ms | 174.335 ms | 169,345,024 |
| Greedy, division + transform reuse | 147.175 ms | 147.172 ms | 139,460,608 |
| Lower-weight alternate, division + transform reuse | 146.386 ms | 146.515 ms | 139,460,608 |

Grouping reduced the median by about 15.3–15.6% against the exact optimized singleton. Every measured paired ratio for those comparisons was at most 0.853. Grouping activates 14 of 23 rows rather than 17. Both paths allocate the same 229,113,856-byte row bank in that campaign. The active size and separate planner residency model therefore carry no claim of measured process peak savings.

For grouped switching, the transform count falls from 355 to 338 after reusing group limbs and to 304 after keeping Q in the NTT domain. Keeping exact division with both changes cut the grouped medians from 162.171/161.232 ms to 147.175/147.172 ms. The tested division-free lifting variant was around 11–13% slower than the optimized exact-division variant under the same transform schedule. Reducing divisions did not predict a runtime improvement here. The two grouped assignments had overlapping latency samples. The lower weight is a deterministic bound component, independent of the observed accuracy on these small workloads.

The native one-56 path measured 167.428 ms with a different extended modulus and evaluation key. It serves as a useful reference alongside the matched repeated kernel. All exact two-42/two-37 modes had absolute complex error at most 3.774·10⁻⁷ across their sampled inputs. Native one-56 reached about 2.012·10⁻⁶. The new two-36 prime pair passed an untimed N=32768 calibration at 4.865·10⁻⁷ with 20 common rows. These observations meet the fixture tolerance of 2·10⁻⁴. No uniform precision certificate or concrete security ranking follows. [Two-36 calibration](../../benchmarks/batch-007-aux36-m1-max.json) · [Security screening](../literature/rns-joint-planning.md)

~~~sh
cd experiments/ckks
# Historical reproduction, from baseline d9269d6.
GOMAXPROCS=2 MOLLU_GROUPED_PREFIX_REPS=5 \
  MOLLU_GROUPED_PREFIX_REPORT=/tmp/mollu-prefix.json \
  go test -run '^TestGroupedPrefixCampaign$' -count=1 -v
GOMAXPROCS=2 MOLLU_GROUPED_PREFIX_REPS=0 MOLLU_GROUPED_PREFIX_AUX36=1 \
  MOLLU_GROUPED_PREFIX_REPORT=/tmp/mollu-prefix-36.json \
  go test -run '^TestGroupedPrefixCampaign$' -count=1 -v
~~~

## Nonadjacent groups on the smaller basis

The next run uses the arbitrary baseline at two 35-bit primes, P=(34357116929,34356068353), with log₂(QP)≈852.0000. The Go kernel accepts nonadjacent pairs while preserving the original rescale order. At each prefix the evaluator restricts the group's index set, reduces from its existing top-level row, and lowers exactly. All 17 prefixes pass the small bit-for-bit reference checks. [Scope and design](../batches/008-indexed-rns.md) · [Prefix implementation](../../experiments/ckks/grouped_prefix_test.go)

At N=32768 the comparison uses the same input/output contract as Batch 007, an identical P basis for both paths and an 18-row shared bank. The highest level has 15 contiguous rows or 14 indexed rows, with 149,422,080 versus 139,460,608 active coefficient bytes and 323 versus 304 transforms. In three paired trials the medians are **158.969 ms** and **146.156 ms**, with indexed switching faster in all three pairs. Both meet the 2·10⁻⁴ sampled complex tolerance. The maximum incremental coefficient residual increases from 166 to 186, while observed max absolute complex errors are 3.640·10⁻⁷ and 3.298·10⁻⁷ respectively. The deterministic digit-weight term is larger for the indexed group assignment (0.187798 versus 0.066705), and the indexed plan uses one extra row at prefix lengths 3 through 5. These tradeoffs explain why the chosen layout depends on the use trace. [Raw three-pair comparison](../../benchmarks/batch-008-kernels-m1-max.json)

~~~sh
cd experiments/ckks
# Historical reproduction, from baseline d9269d6.
GOMAXPROCS=2 MOLLU_GROUPED_PREFIX_AUX35=1 MOLLU_GROUPED_PREFIX_REPS=3 \
  MOLLU_GROUPED_PREFIX_REPORT=/tmp/mollu-prefix-35.json \
  go test -run '^TestGroupedPrefixCampaign$' -count=1 -v
~~~

## Rotation and relinearization composition

Batch 009 exercises the same indexed layout on a rotated affine ciphertext and an unrelinearized degree-two product at N=256 on the full Q and P basis. It applies the public automorphism before key switching for the rotation, and inserts the untouched linear term after switching the quadratic correction for relinearization. Across three runs the rotation accuracy is below 4.24·10⁻⁸ and the incremental relinearization error versus the original decoded quadratic ciphertext is below 3.71·10⁻¹⁷. Both preserve level and scale. The source keys σ(s) and s² are related to s, which places these key rows outside the previous independent-source security argument. The binding full-refresh obligation is the actual bridge and auxiliary subbasis. Under the pinned dense-to-sparse convention, this new P would use only P0 on that edge, and q0/P0≈32. This exceeds the ratio admitted by the full-basis cap design. [Operation specification](../batches/009-grouped-operations.md) · [Tests](../../experiments/ckks/grouped_operations_test.go) · [Raw small-fixture results](../../benchmarks/batch-009-grouped-operations.txt)


## Methodology update

The three-pair order was fixed contiguous first. Batch 010 supersedes its
performance estimate with 24 balanced pairs across four key draws. The
indexed layout was faster in all pairs, with a median indexed/contiguous
ratio of 0.94866 and an inclusive interquartile range 0.93514–0.96439.
Both paths preserved the shared 18-row bank and passed an exact ciphertext
reference and independent sampled slot and coefficient checks. The prior
row, digit-weight and low-prefix tradeoffs remain valid.
[Paired replay and interpretation](../decisions/batches-010-013.md#batch-010)
