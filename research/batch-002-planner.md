# Exact rotation planning for small public CKKS graphs

## Abstract

Independent baby and giant choices can change which rotation keys a public map needs at which levels. An exact search finds such choices for small supports, then prices a whole sequence by the maximum demand for each Galois offset. The eight-slot zero-active fixture has a two-rotation, one-key plan, and a shared composite rotation chain reaches the same counts. On a two-stage fixture, the best three-rotation plan moves one key demand down a level. A four-rotation alternative uses one key throughout.

## Problem and construction

A public map \(A\) has cyclic diagonal masks \(a_k(i)\) for offsets \(k\) in the active set \(S\subset\mathbb{Z}/n\mathbb{Z}\). Its intended output is \(y_i=\sum_{k\in S}a_k(i)x_{i+k}\). For each mask choose \(b_k\), set \(g_k=k-b_k\), and group by \(g_k\). Before that group's rotation, multiply the baby vector by the shifted mask \(a_k(i-g_k)\). Rotation sends the term to \(a_k(i)x_{i+g_k+b_k}\). This directly instantiates Mollu.Diagonal.apply_grouped. The Lean theorem accepts arbitrary splits of every offset. A sparse selection fills inactive offsets with zero masks. [Theorem targets](batch-002-planner-spec.md), [Lean diagonal semantics](../Mollu/Diagonal.lean)

Count one rotation per distinct active nonidentity baby or giant offset in its role. The roles can use the same evaluation key even when both perform a switch. Each transform retains one plaintext mask per offset and consumes one rescale in this CKKS prototype. For every key identity \(j\), a sequence stores that key at the greatest level at which \(j\) is required. This model fixes the cyclotomic ring, physical offset representatives, key, auxiliary basis and gadget profile. A key provisioned at that greatest level must serve lower levels with the same profile. The CKKS check separately generates each candidate's maximal-level bank and verifies that the actual evaluation only needs those keys.

## Exact search and limits

For a stage with \(m\) active offsets, the reference can enumerate \(n^m\) baby assignments. It deduplicates by exact key set and retains the least rotation count for that set. The canonical family restricts the assignments to quotient and remainder by a power-of-two width. The rebased family enumerates all simultaneous opposite translations in both roles. Each family includes options that spend extra rotations for fewer keys.

At a stage boundary, the planner stores one best prefix for each complete key demand map. Appending a stage adds its rotations and joins the demands by componentwise maximum. Equal demand maps have equal extensions for every future plan, so a larger prefix rotation cost can be discarded in that case. Pointwise demand dominance is preserved by maximum and monotone per-key prices, as the new Lean lemma proves. Current byte totals alone do not capture key identity, so the dynamic program keeps incomparable maps. The final frontier consists of nondominated rotation and incremental key-byte pairs. Cached banks are charged by the difference between final and initial bank prices, which models replacing a level-limited key with one that serves the higher demand. [Lean demand monotonicity](../Mollu/Planner.lean)

The Python reference bounds the number of assignments and graph transitions explicitly and reports a budget error when exceeded. The finite search is exact within its declared two-role families, with \(O(n^m m)\) stage enumeration work plus dictionary operations and key sorting. If prefix \(i\) retains \(D_i\) states and the next stage has \(C_i\) local options, the next join costs \(O(nD_i C_i)\) per stage when keys are stored in length-\(n\) demand vectors. The exponential state space limits this reference to small instances.

Composite comparison is different. Given direct keys, the exact reference constructs one deterministic shortest-path tree over rotations of the same input and charges the union of its used baby edges. It charges different giant ciphertext paths separately. The Go comparison uses the specific stride-one chain for the small positive offsets, which reuses the first rotated input. Optimizing arbitrary shared trees, accumulator chains across giant groups, hoisting costs, and mixed-parameter key identity is outside this search.

## Independently checkable instances

| Support or sequence | Result |
| --- | --- |
| \(n=16,\ S=\{5,6,9,10\}\), cached 1, 5, 9 | Canonical schedule needs four rotations and two fresh keys. Width 4 with origin \(-1\) uses three rotations and the cached keys. The unrestricted exact family found the same optimum. |
| \(n=8,\ S=\{0,1,2\}\) | The supplied \(B=\{1\}, G=\{0,1,7\}\) covers all three offsets with three rotations and two keys. \(B=G=\{0,1\}\) also covers them using \((b,g)=(0,0),(0,1),(1,1)\) with two rotations and one key. |
| \(n=8,\ S_0=\{1,3\}, S_1=\{0,3\}\), levels 3 and 2 | A rotation-minimal first stage can use either \(\{1,2\}\) or \(\{1,3\}\). Both cost two keys at the high level. The second can use key 3. A lexicographic local choice of \(\{1,2\}\) needs one additional lower-level key. Joint selection uses the same three rotations without that additional key. |
| \(n=8,\ S_0=\{0,1,2\}, S_1=\{0,2\}\), levels 3 and 2 | Use only key 1 in the first stage. At the second stage, a direct rotation by 2 needs a lower-level key in the three-rotation plan. The four-rotation plan uses key 1 for both roles at the second stage. |

The 16-slot example needs at least three rotations in the two-role model. Two rotations could cover four distinct offsets only by having one nonidentity offset and the identity in each role. All four possible sums would then be active, including zero, which this support excludes. In the eight-slot example, one rotation can cover at most two offsets, so the two-rotation schedule is optimal in this model. The same eight-slot counts are achievable with one key by computing \(R_1(x)\), then \(R_1(R_1(x))\), and using both outputs in the direct map. A reusable key bank by itself says nothing about those paths' noise and latency. [Exact results](../benchmarks/batch-002-planner-exact.json), [Reference code](../experiments/planner.py), [Regression tests](../experiments/test_planner.py)

## Related work and novelty

Halevi–Shoup study hoisted linear transforms and evaluation-key/runtime tradeoffs in HElib. Bossuat et al. give the full-RNS CKKS double-hoisted baseline. Peña, Pindado and Sanz-González §5 and Algorithm 7 analyze its noise and move the giant mask automorphism before gadget decomposition over \(Q\). Our backend instead uses the primitive order in native Lattigo v6.2.0, and it changes only the public pairing and selected keys. [Halevi–Shoup](https://eprint.iacr.org/2018/244), [Bossuat et al.](https://eprint.iacr.org/2020/1203), [Peña et al.](https://opencryptology.org/2026/1340/versions/20261113T083625Z.pdf), [Lattigo v6.2.0](https://github.com/tuneinsight/lattigo/tree/v6.2.0/circuits/common/lintrans)

Akherati and Zhang split the input rotations into two regular layers, then hoist the three layers in total. Their cost model and FPGA results do not bound the sparse two-role search. ARK's Min-KS combines rotations in an arithmetic progression using one key and transfers rotations across neighboring FFT stages. Its input reuse already gives the composite answer on the eight-slot fixture. Joo et al. §5 select rotation paths and optimize key sizes by rotation, modulus level and the auxiliary basis on fixed applications. Lodia addresses confidential sparse matrix patterns through a matrix decomposition, whereas these schedules depend on public active diagonals. The result is a bounded exact planning extension with no novelty claim for the grouping identity, compositional rotation, or level-aware key sizing. [Triple-hoisted BSGS §III](https://arxiv.org/html/2605.17222v1#S3), [ARK §IV-A](https://arxiv.org/html/2205.00922#S4.SS1), [Joo et al.](https://doi.org/10.3390/s25144320), [Lodia](https://eprint.iacr.org/2025/1425)

## Encrypted evaluation

The Go experiment shares an input, ciphertext parameters and the same full direct rotation-key bank across the paired runs. It compares native direct hoisting and native double-hoisted BSGS. The latter scans all canonical widths and minimizes rotations, then giant rotations among ties. The custom path encodes shifted masks using the native Montgomery QP encoder. It hoists a single decomposition for all nonidentity baby rotations, keeps their QP outputs during products, takes one ModDown of each nonidentity giant mask, and performs a final two-polynomial ModDown followed by rescale. The composite baseline uses ordinary rotations and native CKKS public products. The benchmark excludes key generation, mask encoding, input encryption and output decoding. [Encrypted evaluator](../experiments/ckks/batch002_plan.go), [Correctness and timing harness](../experiments/ckks/batch002_plan_test.go)

Each fixture uses a standard-ring, reduced parameter profile with \(N=2048\), eight or sixteen repeated complex slots and input scale \(2^{39}\). The one-stage fixtures end at level 2, and the two-stage fixture ends at level 1. Correctness runs use four diverse paired vectors per fixture and rerun a vector for each independently provisioned minimal bank. The test enforces absolute complex error at most \(10^{-7}\). Native library templates have serialized Galois key prices of 98,432, 131,216, 327,968 and 393,536 bytes at levels 0 through 3 for the fixed auxiliary basis. Actual bank serialization also includes the key-map overhead.

## Security and limitations

The plan depends on public masks, levels and key availability. In a game with a fixed public key bank, evaluating a selected plan is public postprocessing. A deployment that changes the exposed bank or publishes secret-derived sparsity would require a game for that exposure. The fixture has no security estimate, complex worst-case error proof, formal Go refinement, or peak memory measurement. The two-layer search prices key material and rotations, while the latency and allocation experiment separately captures implementation-specific costs.

## Measurements and decision

The Apple M1 Max run used Lattigo v6.2.0 and Go 1.25.2 with one scheduler CPU. The table gives medians of five 150 ms sample means. Serialized minimal banks are measured separately. All timed variants used the same preprovisioned bank within each fixture.

| Workload | Plan | Rotations | Decompositions | Polynomial ModDowns | Minimal bank B | CPU ms |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| Eight slots, \(\{0,1,2\}\) | Native direct | 2 | 1 | 2 | 787,094 | 0.740 |
| | Native BSGS | 2 | 1 | 2 | 787,094 | 0.800 |
| | Supplied split | 3 | 3 | 4 | 787,094 | 1.454 |
| | Arbitrary one key | 2 | 2 | 3 | 393,550 | 1.081 |
| | Composite one key | 2 | 2 | 4 | 393,550 | 1.170 |
| Sixteen slots, \(\{5,6,9,10\}\) | Native direct | 4 | 1 | 2 | 1,574,182 | 0.916 |
| | Native BSGS | 4 | 1 | 2 | 1,574,182 | 0.990 |
| | Rebased | 3 | 3 | 4 | 1,180,638 | 1.502 |
| Two levels, \(\{0,1,2\}\) then \(\{0,2\}\) | Native direct | 3 | 2 | 4 | 787,094 | 1.277 |
| | Native BSGS | 3 | 2 | 4 | 787,094 | 1.408 |
| | Arbitrary three switches | 3 | 3 | 5 | 721,526 | 1.635 |
| | Arbitrary one key | 4 | 4 | 6 | 393,550 | 1.973 |
| | Composite one key | 4 | 4 | 8 | 393,550 | 2.138 |

No variant exceeded \(3.5\times10^{-10}\) complex slot error across the observed common-bank and minimal-bank correctness runs. Native direct hoisting was the fastest baseline throughout. The rebased plan used fewer rotations and needed more time because two separate giant groups introduced extra decompositions and reductions. At the same minimum one-key profile, the arbitrary implementation was faster than the tested composite chain on both fixtures. The first has median allocated bytes per operation of 147,516 and 409,761 respectively. The runtime measurements apply to the specific implementations and public key exposure, and do not establish a throughput gain for deploying smaller banks. [Raw samples and validation](../benchmarks/batch-002-planner-cpu.json)

Retain the key-constrained schedules as memory–latency tradeoffs. In the two-stage fixture, using one key cuts the serialized bank by about half and adds one rotation. The level-aware three-rotation plan preserves the rotation count, saves 65,568 key-bank bytes and increases CPU time. Future work should price giant work and composite-path overlap when searching co-designed layouts, then compare on larger security-reviewed workloads with enough key pressure to matter.

## Reproduction

From the repository root on Python 3.10 or newer and Go 1.25.2

~~~sh
mkdir -p .check
python3 -m experiments.planner > .check/planner-exact.json
python3 -m unittest experiments.test_planner
(cd experiments/ckks && GOMAXPROCS=2 go test -p 2 -c -o ../../.check/ckks-planner.test .)
(cd experiments/ckks && GOMAXPROCS=1 ../../.check/ckks-planner.test -test.run '^TestBatch002Planner$' -test.count=3 -test.v -test.cpu=1) > .check/planner-validate.txt
(cd experiments/ckks && GOMAXPROCS=1 ../../.check/ckks-planner.test -test.run '^$' -test.bench '^BenchmarkBatch002Planner$' -test.benchmem -test.benchtime=150ms -test.count=5 -test.cpu=1) > .check/planner-bench.txt
python3 -m experiments.planner_results .check/planner-bench.txt .check/planner-validate.txt > .check/planner-cpu.json
~~~

The pinned Lean toolchain compiled the dominance theorem, and its axiom inventory is propext, Classical.choice and Quot.sound. The executable four-slot regression independently enumerates all 1,024 assignments of a two-stage graph and checks the exact frontier and grouped outputs.
