# Batch 056 matched blocked complex-step improves storage and misses the speed target

At the same seven-prime Q/P basis, the blocked complex-step
arm with real encrypted output takes **216.61 ms** versus
**225.53 ms** for blocked real CKKS. The paired reduction is
**3.53%**, with all eight observations faster across four
keys. It misses the frozen 5% practical target. It retains
the **9,437,952-byte smaller evaluation-key bank** and equal
2,097,884-byte wire traffic. These are diagnostic measurements
of the same released degree-eight workload as B054 using
fresh keys.
[Frozen protocol](../batches/056-matched-blocked-complex-ffn.md) ·
[Raw timing receipt](../../benchmarks/batch-056-stories-ffn-matched-blocked-m1max.json) ·
[Independent audit](../reviews/batch-056-independent.md)

| Real-output arm | Complete median | Activation median | Serialized evaluation bank | Median allocated bytes |
| --- | ---: | ---: | ---: | ---: |
| Blocked real F | 225.53 ms | 36.41 ms | 255,875,702 B | 41.53 MB |
| Library integral E | 228.11 ms | 48.09 ms | 246,437,750 B | 42.39 MB |
| Blocked integral E′ | 216.61 ms | 36.46 ms | 246,437,750 B | 38.90 MB |

Both blocked activations use four ciphertext products, five
physical rescales and four multiplicative levels. E′ exploits
the integral structure `z R(z²)+b₂ z²`, aligning the last even
term at the final raw product scale. It retains the same late
real extraction as E. The arithmetic optimization reduces
paired complete time versus E by 4.94%. E′ and F have similar
activation times. Most of the remaining saving comes from
moving the early high-cap conjugation to a later cap. The
late extraction costs a median 2.59 ms.
[Pinned evaluator](../../experiments/quantized/stories_ffn_blocked_eight_test.go)

The E′/F paired median ratio is 0.964706. The order strata
are 0.952879 and 0.967195, with a full range 0.948414–0.971930.
The paired median absolute saving is 7.91 ms. Including
measured setup and only two requests gives a ratio of 0.977042.
The combined process peak is 1.39 GB. The key-bank geometry
and allocated byte delta are measured separately, and no
per-arm resident peak is claimed.
[Timing and wire replay](../../benchmarks/batch-056-stories-ffn-matched-blocked-comparison.json)

Each arm returns degree one at level zero and scale `2^34`.
The held-out worst-row errors are 6.63% for F and 7.17% for
E′. Maximum absolute correspondence error for E′ is 0.0001405,
below the existing 0.0005 gate. Ordinary ring basis
compatibility aligns the matched parameter comparison.
Joint key security and full model continuation still need
their own evidence.
[Correctness qualification](../../benchmarks/batch-056-stories-ffn-matched-blocked-gate.txt)

Keep the observable storage reduction and modest timing
direction. The first advantage at the stronger degree-eight
control is below the practical threshold even when the
operator schedules match. Retain the measured degree-ten
comparison separately. The exact BGV track's new constraint
is single-exit-limb precision in the possible two-lane wider
central-basis profile.
[Batch 053 comparison](batch-053.md) ·
[Exact alternative](batch-055.md)

## Reproduction

Create the frozen B054 fixture, build outside timing, and
make a fresh output path. The archived replay additionally
checks the source and fixture digests.
[Fixture build](batch-054.md#replay)

```sh
mkdir -p .check/b056
(cd experiments/quantized && GOMAXPROCS=2 go test -mod=readonly -p=1 -c \
  -o ../../.check/b056/quantized-ffn.test)
ffn_sources=experiments/quantized
export MOLLU_STORIES_FFN_SOURCE_SHA256="$(cat "$ffn_sources"/stories_ffn_ckks_test.go \
  "$ffn_sources"/stories_ffn_factored_test.go "$ffn_sources"/stories_ffn_blocked_eight_test.go \
  | shasum -a 256 | cut -d' ' -f1)"
export MOLLU_STORIES_FFN_FIXTURE="$PWD/.check/b054/encrypted-fixture.json"
GOMAXPROCS=1 GOGC=100 MOLLU_STORIES_FFN_PREFIX=1 \
  MOLLU_STORIES_FFN_RECEIPT="$PWD/.check/b056/replay-timing.json" \
  .check/b056/quantized-ffn.test -test.v -test.run '^TestStoriesFFNCKKSMatchedBlockedComparison$'
python3 -m experiments.stories_ffn_matched_blocked_compare --check-current-sources \
  | diff - benchmarks/batch-056-stories-ffn-matched-blocked-comparison.json
```

## Verification

On the Apple M1 Max running Darwin 27.2.0 ARM64, `tools/verify.sh`
passed with Lean 4.29.1, Go 1.25.2, Python 3.12.10 and NumPy 2.3.5.
The gate replayed the Lean library, audited axioms and theorem
interfaces, checked both timing-receipt replays, and passed 66 Python
tests and both Go suites. The pinned `tools/check-independent.sh`
run checked 32,434 declarations with nanoda and reported zero errors.
The timing-receipt replay verifies the recorded observations and
their aggregation. The source restoration patch also recovered the
exact Batch 054 evaluator digest in a separate checkout.
