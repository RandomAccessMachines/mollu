# Batch 052 independent encrypted-cost review

I recomputed the timing and accuracy statistics from the complete
common-basis campaign. Each of the five arms has two matched width-32
observations in each of four fresh key blocks. The recorded order
matches the frozen schedule, all 256 held-out row indices appear
once per arm, and the warmup rows are disjoint. All measured outputs
meet the level-zero degree-one contract and both accuracy gates.
The largest sampled relative row error is 2.361% in the terminal
complex-step arm. The four keys are the independent timing blocks.
The timings are diagnostic on the shared CPU host.
[Frozen experiment](../batches/052-interval-controlled-ffn.md) ·
[Raw common-basis receipt](../../benchmarks/batch-052-stories-ffn-cpu-m1max.json) ·
[Go runner and receipt schema](../../experiments/quantized/stories_ffn_ckks_test.go)

| Arm | Median complete time | Median server time | Serialized evaluation bank | Median allocation |
| --- | ---: | ---: | ---: | ---: |
| A separate projections | 403.47 ms | 397.18 ms | 311,454,062 B | 50.24 MB |
| B packed-split | 290.82 ms | 284.76 ms | 326,135,398 B | 51.79 MB |
| C packed-factored | 300.94 ms | 294.88 ms | 326,135,398 B | 63.51 MB |
| D complex-step terminal | 270.26 ms | 264.15 ms | 311,454,062 B | 47.31 MB |
| E complex-step real output | 272.66 ms | 266.58 ms | 313,027,158 B | 47.84 MB |

B is the fastest passing real-output control in this campaign.
E/B has a paired complete-time median of 0.936923. The four
block medians are 0.923257, 0.939487, 0.937162 and 0.942495,
with E faster on all eight paired observations. Its bank is
13,108,240 bytes smaller and median allocation is about 3.94 MB
lower. Their prepared diagonal coefficient footprint is the same
125,435,904 bytes. All arms transfer 2,360,044 native serialized
bytes per request and reply. E/C has a paired ratio of 0.907435.
E also runs faster than A and uses 1,573,096 more evaluation-key
bytes. These comparisons include encryption, the complete server
pipeline, both codec round trips, decryption and client release.
They leave setup measured separately. The 2,312,323,072-byte process
peak includes the prepared plans and all arms. Allocator churn and
serialized bank size remain separate from per-arm peak residency.

B and E have the same Galois elements and relinearization cap.
The only cap change is complex conjugation, element 32767,
which moves from level six to level one. This accounts for
13,107,200 bytes of the bank reduction as coefficient payload.
The remaining 1,040 bytes come from the serialized structure.

D/B has a paired complete-time median of 0.929852. D uses terminal
imaginary release, exposing the complementary component of the
deterministic polynomial to the decrypting client. E does late
homomorphic real extraction and has the real-output interface.
In the common-basis experiment E's sampled backend residual
reaches 0.000212. B's reaches 0.0000103 in the same output units.
Both pass the fixed model-correspondence gate.

## Parameter and exposure geometry

All common-basis arms use standard CKKS at `N = 16384`. Exact
inspection of the ordered eight Q primes and one P prime in the
receipt gives `log2 Q = 285.000123826157` and
`log2(QP) = 337.000123826283`. The highest rotation-key prefix
exposes the full product. The ternary secret uses nonzero
probability 2/3. The discrete Gaussian has standard deviation
3.2 and bound 19.2. With the existing ordinary-LWE approximation
and its cap of 2N samples, the unadjusted local primal and dual
costs are 171.35 and 174.57 classical log bits. The modulus is also
below the 430-bit Bossuat screening ceiling for this degree and
sampler. These estimates address ordinary attack models. The
differing sets of rotation payloads and the relinearization of
secret powers give different key-dependent transcripts. Joint
evaluation-key security and approximate-decryption security remain
open across these arms.
[Local screening model](../../experiments/lattice_security_audit.py) ·
[Bossuat et al. Table 5.2](https://cic.iacr.org/p/1/4/26/pdf)

The smaller-P correctness pilot used `P = 1099511922689`.
All five arms missed the unchanged absolute correspondence limit
of 0.0005. Maxima ranged from 0.000937 in A to 0.059915 in D.
The measured comparison used the same Q chain with
`P = 4503599627763713`. The fixed retry and the later timing
campaign passed all five arms. One P limb is stored in both
profiles, leaving the native byte count unchanged for each arm.
The effect is consistent with lower switching error at larger P
and the complex-step factor `1/ε = 64` amplifying imaginary
error. The pilots use new key and encryption draws, so these
observations bound neither a minimum P nor a uniform error law.
[P40 failure](../../benchmarks/batch-052-stories-p40-gate.txt) ·
[P52 correctness retry](../../benchmarks/batch-052-stories-p52-gate.txt)

## Alternative arithmetic and scope

The Batch 051 integer-valued symmetric factorial basis reduces the
frozen centered word range from 103 to 96 bits, compared against
dyadic powers with exact fixed-divisor and weight-content
normalization. The two optimized bases selected the same projection
scales. Three 50-bit plaintext lanes become two, and at 55 or 60
bits both profiles require two. The exact residue replay produces
no wraps across the 512 rows at any tested cap. Both grade-six
integer profiles fail the fresh model gate, at 28.94% and 29.86%
worst-row error. In stock Lattigo v6.2, each T must fit in Q's
bottom prime. The B052 bottom prime is near 2^47, whose square is
below even the 96-bit candidate's calibrated centered width.
The arithmetic lane reduction therefore concerns a separate
BGV parameter policy and leaves encrypted execution untested.
[Exact-basis receipt](../../benchmarks/batch-051-stories-ffn-exact-basis.json) ·
[Lattigo BGV parameter checks](https://github.com/tuneinsight/lattigo/blob/v6.2.0/schemes/bgv/params.go)

The separate Batch 049 tight-transport classifier still shows a
BGV/standard-CKKS paired ratio of 0.625503 and a BGV/real-CI-CKKS
ratio of 0.633598. I reproduced these directly from the raw time
pairs. All three classifiers have empty evaluation banks at
`N = 4096` and share the 6,946,848-byte tight-packed request.
The exact response saves 128,000 bytes. Batch 052 measures a
gated FFN optimization within CKKS, with a different payload,
geometry and key exposure.
[Classifier raw timings](../../benchmarks/batch-049-column-transport-m1max.json) ·
[Classifier decision](../decisions/batch-049.md)
