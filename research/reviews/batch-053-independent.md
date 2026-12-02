# Batch 053 independent tuned-prefix review

I matched every encrypted pair by key block and within-block trial.
The shortest implemented real-output control is also the fastest
control in this campaign. It is C, the packed real-factored arm.
For E, the complex-step arm with server-side real extraction, the
median complete time is 228.14 ms against C's 249.63 ms. The median
of the eight paired ratios is 0.913197. The four block medians are
0.911400, 0.911612, 0.918174 and 0.912472, with E faster in all
eight observations. The paired server-time median is 0.911371.
The shared CPU window supports a diagnostic interpretation.
[Frozen protocol](../batches/053-tuned-prefix-ffn.md) ·
[Raw prefix receipt](../../benchmarks/batch-053-stories-ffn-prefix-m1max.json)

| Statistic | C real factors | E real complex step |
| --- | ---: | ---: |
| Median process CPU per observation | 249.92 ms | 228.38 ms |
| Serialized evaluation bank | 255,875,702 B | 246,437,750 B |
| Prepared public diagonal coefficients | 117,047,296 B | 117,047,296 B |
| Request and reply | 2,097,884 B | 2,097,884 B |
| Median allocated bytes | 55.97 MB | 42.39 MB |
| Median arm key generation and context creation | 453.62 ms | 436.85 ms |
| Aggregate held-out relative error | 0.2110% | 0.2886% |
| Worst held-out relative row error | 1.9730% | 2.3556% |

The 9,437,952-byte serialized bank difference comes from one
cap change. C and E have the same 26 Galois elements and a
relinearization key capped at level five. Element 32767
implements conjugation. Its cap is five in C and one in E.
With one P limb and one digit per Q limb, the coefficient payload
at cap L is `2 × 8 × N × (L+1) × (L+2)` bytes. The two
caps give a payload difference of 9,437,184 bytes. The remaining
768 bytes belong to the serialized structure. E's median
projection and activation spans are 124.10 and 48.80 ms against
135.44 and 61.64 ms for C. Their down maps each take about 47.2 ms.
E pays a separate median 2.58 ms for late real extraction. These
stage medians explain the direction of the complete comparison.
The recorded 2,223,538,176-byte process peak spans all arms,
including their setup. Per-arm peak live memory remains open.

The two measurements use the same fixture, profile, held-out
trace, declared source and executable hashes. I recomputed
the recorded executable hash from the precompiled binary.
Every arm uses the same ordered four-block schedule as Batch 052.
The two within-block trials are paired on row indices and cover
all 256 held-out indices. Each pair occurs twice in both execution
orders at the block level. Both campaigns use the same calibration
warmup rows and workload. Batch 053 uses fresh keys, so the latency
comparisons above stay inside its four key blocks.

All five arms passed the cohort and worst-row fidelity gates.
All 60 warmup and timed observations have degree one, level zero,
8,192 slots and log2 scale 34. Their sampled backend residuals are
finite and at most 0.0005. C and E reach absolute maxima of
0.00001054 and 0.00014228 in output units. The terminal D arm
has a different release contract and remains a secondary result.
[Common-basis cost review](batch-052-ffn-cost-independent.md)

I checked the Q list for each arm as an exact ordered prefix.
Separate and packed-split keep all eight Q primes and use level
seven input. C, D and E remove the same last prime `17180557313`
and use level six input. Each arm has the unchanged P prime
`4503599627763713`. Both C and E expose the full seven-prime
prefix at their input-side rotations, giving `log2(QP) =
303.000066041186` under their shared sampler descriptions.
Their remaining key-dependent transcripts differ through the
conjugation cap. Ordinary symmetric ciphertexts project along
the shared ordering at fixed input encoding. Joint evaluation-key
security and approximate-decryption security remain open.
The result supports the prescribed diagnostic latency
and material criteria against the strongest recorded real
control. Its scope is one block, model, packing and workload.
[Exact schedules and memory measurements](../../benchmarks/batch-053-stories-ffn-prefix-m1max.json)
