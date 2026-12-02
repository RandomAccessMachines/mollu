# Batch 061 independent review

The half-packed CI-CKKS arm meets the sampled qualification on all
512 rows. Against the matched blocked complex E′ arm it is slower
in all eight recorded latency pairs and uses 1,573,008 more
serialized key bytes, with equal ciphertext wire and public diagonal
bytes. CI reduces the difference from the intended real polynomial
gate. The unreserved campaign does not establish confirmatory
performance. Keep CI as a comparator for this workload.
[Qualification protocol](../batches/061-real-ci-gated-ffn.md) ·
[Timing protocol](../batches/061-real-ci-timing.md) ·
[Raw qualification](../../benchmarks/batch-061-stories-ffn-ci-qualification-m1max.json) ·
[Raw timing](../../benchmarks/batch-061-stories-ffn-ci-timing-m1max.json)

## Basis, arithmetic and qualification

Both receipts bind the exact Batch 054 fixture from the Batch 056
comparison, with matching held-out trace and profile hashes. I matched
both ordered Q/P bases, verified primality and congruence to 1 modulo
65,536, and computed `log₂(QP)=303.000418`. The rings each store 16,384
coefficients per limb. Standard uses 8,192 complex slots and CI uses
16,384 real slots. Both release 32 queries with all 64 output coordinates
in their first 2,048 slots. All records show degree one, level zero and
log₂ scale 34. The runner checks NTT, batching and Montgomery metadata
as well as finite decoded values. The matching physical modulus, rank,
and sampler descriptions leave the ring-specific security and
related-key transcript obligations open. Each arm draws its own secret
with the same ternary nonzero probability `2/3` and error sampler
parameters `sigma=3.2` and `bound=19.2`.
[Batch 056 receipt](../../benchmarks/batch-056-stories-ffn-matched-blocked-m1max.json) ·
[CI evaluator](../../experiments/quantized/stories_ffn_real_ci_test.go)

Both paths use four ciphertext products and five activation rescale
calls. CI evaluates the real gate in one half and uses a saved affine
ciphertext rotated by 8,192 to supply its up multiplier. The pinned
automorphism uses the minimum of the saved operand's level 5 and the
level-2 destination. This one switch precedes the last product. The real
weights include a factor of 8 in the down map to restore the up scale.
The released prefix sums four blocks within its own half, and all down-map
weights in the other half are zero. E′ computes the blocked complex
antiderivative and extracts its imaginary signal into a real
ciphertext using level-1 conjugation before the last rescale.
These are matched arithmetic counts for different representations.
The finite complex step changes the exact polynomial result.
[Blocked evaluator](../../experiments/quantized/stories_ffn_blocked_eight_test.go) ·
[Pinned automorphism](https://github.com/tuneinsight/lattigo/blob/v6.2.0/core/rlwe/evaluator_automorphism.go)

I independently recomputed each request's expected energy from the
fixture and the aggregate, worst-row and maximum error summaries
from the recorded residuals. The raw comparison stores summary errors.
The full decoded vectors are unavailable for an independent
ciphertext-to-slot replay. For CI, each of the four sampled stage
levels and scales matches the recurrence with the actual Q values.
Its held-out stage maxima for affine, alignment, polynomial and gated
product are `4.18785e-6`, `4.47443e-6`, `5.26092e-5` and `2.04508e-5`.
The largest held-out clear `|t|` and `|U|/8` are 0.8652263 and 0.4326873.

| Arm | Qualification calibration aggregate / worst | Qualification held-out aggregate / worst | Timed held-out aggregate / worst | Timed maximum own-reference error |
|---|---:|---:|---:|---:|
| Standard E′ | 0.700293% / 5.528336% | 0.697639% / 7.157622% | 0.697635% / 7.157988% | 1.39141e-4 |
| CI | 0.642070% / 5.053802% | 0.638696% / 6.628038% | 0.638740% / 6.633325% | 1.04635e-4 |

E′'s timed maximum difference to the real gate is `5.48168e-3`
and its own-reference error is `1.39141e-4`. CI's reference is
the real gate, so both of its maxima coincide. This separates the
observed approximation difference from the sampled CKKS residual.
Neither the stage checks nor the real-slot structure gives a uniform
precision certificate or a claim about unreleased coordinates.

## Paired workload and real key costs

The actual execution order was AB, BA, BA, AB, with A denoting E′.
Each block uses independent keys across arms and two paired held-out
inputs. The declared warmup rows 2–33 are disjoint; there is one
warmup per arm and block. All 256 held-out row IDs occur once per
arm in the timed observations. The complete duration equals the
sum of the raw stage durations in every request. Public preparation,
bank generation, trusted diagnostics and measurement reads sit outside
the complete span. CI's alignment and E′'s extraction are subspans.
[Timing adapter](../../experiments/quantized/stories_ffn_real_ci_timing_test.go)

| Arm | Complete median | Online median | Serialized bank | Median allocated bytes | Request and reply |
|---|---:|---:|---:|---:|---:|
| Standard E′ | 216.902 ms | 211.329 ms | 246,437,750 B | 38,900,664 B | 2,097,884 B |
| CI | 231.298 ms | 225.408 ms | 248,010,758 B | 39,006,936 B | 2,097,884 B |

The median paired ratio is 1.067116. The sample quartiles are
1.058579–1.073195 and the range is 1.050647–1.096768. The paired
median delta is +14.546916 ms, with a range of +11.092834 to
+20.927333 ms. Block medians are 1.055373, 1.059359, 1.070834 and
1.086574. E′-first and CI-first medians are 1.068240 and 1.067116.
The independent experimental units are the four key blocks.
CI spends +7.739 ms in the median paired projection delta and
+6.875 ms in activation. Both differences are positive in every
pair. These stage medians explain the result without summing
marginal medians into a new estimator. The shared-host campaign
misses the frozen 5% practical latency target.

Each prepared public operand bank uses 117,047,296 coefficient
bytes. I reconstructed the two serialized evaluation-bank sizes
from the caps and the pinned serialization. E′'s Galois cap
histogram is `{0: 2, 1: 9, 6: 15}` and CI's is
`{0: 2, 1: 8, 2: 1, 6: 15}`. Both relinearization keys
have cap 5. The bank delta comes from replacing one level-1
conjugation with one level-2 rotation. Both layouts also include
Galois element 1 at cap 6. Pinned BSGS skips the zero baby
rotation, handles the zero diagonal directly and only key switches
for nonzero giant steps. The identity entry accounts for a modeled
14,681,336 serialized bytes in each bank. It is common to both
measurements and has no online consumer in this code. A pruned
deployment needs its own regression, and the current byte receipts
describe the actual issued banks. The 1,113,522,176 B process
high-water RSS spans both arms. The per-request allocation deltas
measure churn.
[Pinned BSGS evaluator](https://github.com/tuneinsight/lattigo/blob/v6.2.0/circuits/common/lintrans/lintrans_evaluator.go) ·
[Pinned key serialization](https://github.com/tuneinsight/lattigo/blob/v6.2.0/core/rlwe/keys.go)

## Provenance and disposition

The retained binaries report Go 1.25.2 and Darwin ARM64.
Lattigo v6.2.0 is pinned by the module. I matched both binary
hashes, both ordered source bundles, and the archived fixture.
The raw timing JSON matches the local record for execution
`B8DEA6FE-F800-47E1-B31E-A5EFD91815CE`. The source hash is
`9b14cd9b16a08c17ba62bf17b71d594c39bf736b782e4949e9aeeaf15014066b`
and the timing binary hash is
`6777b57f2ce0d8a116df8bcf748109df40af9d10ef15d4f01c99ce084fb0b9f6`.
The preflight bytes, postflight timing digest, wall-clock bracket
and successful command exit agree. The preflight sampled a Codex
process at 23.5% CPU, and postflight had no process at the 10%
threshold. This is an identity and snapshot check for a diagnostic
run. Process sampling supplies no continuous isolation evidence.
[Process snapshots](../../benchmarks/batch-061-stories-ffn-ci-process-snapshots.json)

I independently ran the small exact packing and encrypted small tests
from the retained qualification binary on Darwin ARM64. Both passed.
I used the archived full-ring results and did not rerun qualification
or timing. The public CI ring and blocked gate are prior mechanisms.
The reviewed contribution is the applied half-packing schedule and
its scoped correctness and cost comparison. The evidence supports a
closer real-gate output at higher observed latency and issued key size.

```sh
GOMAXPROCS=1 .check/b061/quantized-ci.test -test.v \
  -test.run '^TestBatch061StoriesCI(ExactPacking|Small)$'
python3 -m experiments.stories_ffn_ci_replay --check-current-sources \
  --fixture .check/b054/encrypted-fixture.json --binary .check/b061/quantized-ci-timing.test \
  | diff -u benchmarks/batch-061-stories-ffn-ci-comparison.json -
```
