# Batch 054 the stronger degree-eight real control closes the speed claim

The six-arm test exercised a new 256-position cohort of the
first pretrained Stories260K gated feed-forward block. Real
complex-step used **9,437,952 fewer serialized evaluation-key
bytes** and tied ciphertext traffic against the fastest real
CKKS control. Its paired complete latency ratio was **1.010707**.
The blocked real control took a median **225.95 ms**, compared
with **227.73 ms** for complex-step with server-side real
release. Complex-step's median was slower in all four key
blocks. Both return degree-one real ciphertext at level zero.
[Frozen gate and timing protocol](../batches/054-fresh-degree-eight-ffn.md) ·
[Raw measurements](../../benchmarks/batch-054-stories-ffn-degree-eight-m1max.json) ·
[Independent replay](../reviews/batch-054-independent.md)

The degree-eight coefficients were locked to their prior
binary64 export before capture. The new separated and
integrated ideal polynomials pass on both the full cohort
and the 245 positions with previously unseen feature
bytes. Their full-block worst-row errors are 6.63% and 7.16%.
The exact lifted per-sample difference peaks at 0.00545649
in absolute output units. The encrypted confirmation
residuals are separate from this approximation error.
[Transfer and exact difference receipt](../../benchmarks/batch-054-stories-ffn-transfer.json) ·
[Encrypted correspondence log](../../benchmarks/batch-054-stories-ffn-degree-eight-gate.txt)

## What changed in the real control

At `S=t², R=S²`, arm F forms `G=a6 S+a8 R`.
It then evaluates
`U(a0+a1*t+a2*S+a4*R+R*G)` with four ciphertext
multiplications and five physical activation rescales at
depth four. Public scalar terms enter at the existing
raw product scale before its rescale. The unrounded
`S²` supplies the leading term of G and a rescaled
copy supplies R. This lets the down map use a viable
plaintext scale. Trial bridges with a large separate
common scale missed the old-data precision margin.
The blocked control is a specialized member of the
Paterson–Stockmeyer evaluation family.
[Development precision screen](../../benchmarks/batch-054-blocked-eight-development.json) ·
[Implemented schedule](../../experiments/quantized/stories_ffn_blocked_eight_test.go) ·
[Paterson–Stockmeyer](https://doi.org/10.1137/0202007)

| Arm | Q primes | Complete median | Serialized key bank |
| --- | ---: | ---: | ---: |
| Separate real | 8 | 403.94 ms | 311,454,062 B |
| Packed split | 8 | 290.45 ms | 326,135,398 B |
| Packed factored | 7 | 238.72 ms | 255,875,702 B |
| Packed blocked real | 7 | 225.95 ms | 255,875,702 B |
| Terminal complex-step | 7 | 224.93 ms | 244,864,654 B |
| Real complex-step | 7 | 227.73 ms | 246,437,750 B |

The matched seven-prime request and reply use 2,097,884
bytes. The real complex-step bank uses a late cap-1
conjugation in place of F's cap-5 conjugation. F's
activation median is 36.48 ms versus 48.06 ms for the
complex-step library polynomial. Real complex-step
allocates 0.86 MB more per request than F. Its median
ratio with all preparation and only two requests is
0.9930, also short of the 5% practical target. Peak RSS is
the complete campaign peak. Timing remains diagnostic
on a shared host.
[Replayed summary and order strata](../../benchmarks/batch-054-stories-ffn-degree-eight-comparison.json)

Keep the older degree-ten result within its original
workload and controls. At degree eight there is a key-bank
trade-off and the stronger real arm closes the latency
claim for the library-based integrated polynomial. The
next test applies the same blocked arithmetic to the
integral itself, keeping output contract, Q/P, packing
and key distributions fixed.

## Replay

Use the pinned Batch 050, 051 and 052 capture manifests.
The lock precedes the new trace capture. The last command
checks the archived result, and a fresh timed run uses a
new receipt path.

For the exact B054 evaluator, start in a separate checkout
of the revision that introduces this report and apply
`git apply --unidiff-zero benchmarks/batch-054-evaluator-source.patch`
before building. The three source files then match the
recorded concatenated hash. The current runner also
exposes the same B054 timing entry.
[Exact source recovery patch](../../benchmarks/batch-054-evaluator-source.patch)

```sh
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1
mkdir -p .check/b054
p050=.check/b050/stories260k-ffn-trace.json
p051=.check/b051/fresh/stories260k-ffn-trace.json
p052=.check/b052/fresh/stories260k-ffn-trace.json
python3 -m experiments.stories_ffn_degree_eight lock "$p050" "$p051" "$p052" \
  > .check/b054/profile.json
python3 -m experiments.capture_stories_ffn --out .check/b054/fresh \
  --prompt-file research/fixtures/stories260k-ffn-054-prompts.json \
  --prompt-sha256 b4af584d9f020851b4a03ae0e0ac5b89d3a8727d732f4066ed439cb86f388d00
python3 -m experiments.stories_ffn_degree_eight evaluate "$p050" "$p051" "$p052" \
  .check/b054/fresh/stories260k-ffn-trace.json .check/b054/profile.json \
  --go-fixture .check/b054/encrypted-fixture.json > .check/b054/transfer-replay.json
(cd experiments/quantized && GOMAXPROCS=2 go test -mod=readonly -p=1 -c \
  -o ../../.check/b054/quantized-ffn.test)
ffn_sources=experiments/quantized
export MOLLU_STORIES_FFN_SOURCE_SHA256="$(cat "$ffn_sources"/stories_ffn_ckks_test.go \
  "$ffn_sources"/stories_ffn_factored_test.go "$ffn_sources"/stories_ffn_blocked_eight_test.go \
  | shasum -a 256 | cut -d' ' -f1)"
export MOLLU_STORIES_FFN_FIXTURE="$PWD/.check/b054/encrypted-fixture.json"
GOMAXPROCS=1 GOGC=100 MOLLU_STORIES_FFN_PREFIX=1 \
  MOLLU_STORIES_FFN_RECEIPT="$PWD/.check/b054/replay-timing.json" \
  .check/b054/quantized-ffn.test -test.v -test.run '^TestStoriesFFNCKKSDegreeEightComparison$'
python3 -m experiments.stories_ffn_degree_eight_compare \
  | diff - benchmarks/batch-054-stories-ffn-degree-eight-comparison.json
```
