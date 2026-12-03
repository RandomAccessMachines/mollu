# Batch 239 · BGV is faster in the diagnostic, and packed standard CKKS carries fewer bytes

The trained classifier's three-arm comparison completed in a bound CPU
window. Direct four-column CI-CKKS failed the frozen 0.25 error gate in
three extrema warmups, so the campaign is ineligible for the runtime
decision. Standard CKKS and BGV each passed all 36 warmup and timing
observations. Across their twelve independent key blocks the diagnostic
BGV/standard paired wall ratio was **0.64023**. Standard's packed
response saves **1,059,840 B** over the qualifying BGV transaction. The
frozen series closes on the accuracy failure, with no replacement draw.
[Protocol](239-classifier-transaction-spec.md) ·
[Raw campaign and observer](../../benchmarks/batch-239-classifier-transaction/3b082775-f4e2-460a-8aab-8d1dc082ae7e) ·
[Independent review](../reviews/batch-239-independent.md)

| At 512 queries, N=4,096 | Gates (including warmups) | Worst absolute score error | Complete median wall, diagnostic | Complete tight wire | Median online allocation volume |
| --- | ---: | ---: | ---: | ---: | ---: |
| BGV, ten replies | 36/36 | 0 | 30.691 ms | 8,303,680 B | 33,115,364 B |
| Standard CKKS, two replies | 36/36 | 0.07538 | 47.837 ms | 7,243,840 B | 43,050,820 B |
| Real CKKS, three replies | 33/36 | 0.29314 | 47.599 ms | 7,392,320 B | 42,145,836 B |

Every timed input passed in all arms. The failed CI extrema were in
draws 6, 8 and 11. Their maximum complex score errors were 0.28241,
0.25723 and 0.29314. All three retained correct integer rounding and
passed the hidden gate. The stricter error gate remains part of
admission. The larger native campaign supersedes general deployment
admission based on the eight passing B238 cohorts. Keep the original
real-CKKS ten-column reply as the qualified real-ring control.

The BGV/standard block-summed wall ratios range from 0.62859 to
0.65189 with middle quartiles [0.63833, 0.64421]. The median difference
is −34.342 ms per two transactions, and the process-CPU ratio is
0.64028. BGV-first and standard-first wall strata have medians 0.63965
and 0.64170 respectively. The comparisons retain all observations,
including blocks with a real-CKKS warmup failure. Latency and joint
targets are unevaluated. The independent experimental units are the
twelve key blocks, each containing two timed transactions per scheme.
[Complete statistics and per-block results](../../benchmarks/batch-239-classifier-transaction/3b082775-f4e2-460a-8aab-8d1dc082ae7e/summary.json)

The complete spans include encryption and both in-process wire
directions. Both trained nonlinear layers execute, followed by client
decryption and reconstruction of all ten scores. The packed real and
standard replies use three and two actual decryptions respectively.
No evaluator key is issued. Setup and the hidden and expected-score
checks sit outside the elapsed path. Stage medians put the largest
BGV/standard differences in encoding plus encryption (12.592 vs
20.627 ms) and in the first degree-two stage (4.996 vs 13.291 ms).
These times compare the actual configurations, which have different
ordered Q and rescale placement. Allocation volume describes
allocated objects, without a per-arm residency measure. The wire
values measure both emitted tight frames and exclude network latency.

## Reproduce

The clean compiled source is `39784f25e2bb8244282922d7ad8548d818e9a5ae`.
The macOS 27.2.1 ARM64 M1 Max binary has SHA-256
`fc65ec4e69c3cd270781d9746d74989bec654b3fee7759a3364c73a9c76895bf`.
The run used Go 1.25.2, GOMAXPROCS=1, GOGC=100 and
GOMEMLIMIT=2200MiB. Public fixtures were frozen. Encryption and key
draws used fresh native entropy. The observer recorded the bound
process and command across five snapshots in a 5.713-second launch,
with no sampled interference and a maximum 2.103-second gap.
The coordinator's reservation covered the execution. The actual
runner exited 1 after recording each of the three failed gates.
The immutable campaign SHA-256 is
`fac02ea08f9213f27ef378867973078dc3416032d8626628b924d6abd0293695`.
The analysis remains diagnostic despite the valid execution binding.
Neither joint parameter security nor uniform complex precision is
established by this workload.
[Launch manifest](../../benchmarks/batch-239-classifier-transaction/3b082775-f4e2-460a-8aab-8d1dc082ae7e/expected.json) ·
[Prune hold](../../benchmarks/batch-239-classifier-transaction/prune-hold.json)

```sh
bundle=benchmarks/batch-239-classifier-transaction/3b082775-f4e2-460a-8aab-8d1dc082ae7e
python3.12 -B -m experiments.replay_b239_classifier_transaction "$bundle" --verify-summary
python3.12 -B -m unittest experiments.test_execution_provenance experiments.test_b239_classifier_transaction
```

The native launcher uses `python3.12 -B -m experiments.observe_cpu_window
prepare --mode classifier-transaction --output <empty-build-path>`.
From a new executable bound to the clean pinned source, supply a fresh
exclusive allocator grant and acknowledged Prune hold to
`observe_cpu_window run --mode classifier-transaction`. The existing
receipt records the native command, fixture and environment. The
original series remains closed.
