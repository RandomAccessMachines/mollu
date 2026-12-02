# Batch 053 the real-output gain survives shorter prefixes

Using the same seven-prime ordered Q/P basis, real
complex-step takes **228.14 ms** versus **249.63 ms** for
balanced real factoring, the fastest passing real control.
The paired median is **8.68% lower**. The evaluation bank
falls from 255,875,702 to 246,437,750 bytes, with unchanged
2,097,884-byte request-plus-reply traffic. The model is the
same pretrained Stories260K block and the timing includes
both client boundaries. All eight timed pairs favor the
candidate across four fresh key blocks. Timing is diagnostic
on the shared CPU.
[Frozen experiment](../batches/053-tuned-prefix-ffn.md) ·
[Raw observations](../../benchmarks/batch-053-stories-ffn-prefix-m1max.json) ·
[Independent review](../reviews/batch-053-independent.md)

| Arm | Q primes | Median complete time | Serialized key bank | Request + reply |
| --- | ---: | ---: | ---: | ---: |
| Separate real projections | 8 | 402.34 ms | 311.454 MB | 2,360,044 B |
| Packed split | 8 | 293.19 ms | 326.135 MB | 2,360,044 B |
| Packed factored | 7 | 249.63 ms | 255.876 MB | 2,097,884 B |
| Terminal complex step | 7 | 227.02 ms | 244.865 MB | 2,097,884 B |
| Real complex step | 7 | 228.14 ms | 246.438 MB | 2,097,884 B |

The real candidate reduces median per-request allocation
from 55.97 MB to 42.39 MB against factoring. The actual
bank delta comes from conjugation key 32767. The real
baseline needs it at Q cap 5 to split the combined gate
and up branches. The candidate uses cap 1 after the down
map. The other key geometries match. Peak process RSS
is 2.22 GB for the full campaign rather than separate
workers for each arm.

The median paired ratios are 0.9114 when the candidate
runs first and 0.9141 when it runs second. Individual
ratios span 0.9083–0.9206. The paired median difference is
21.65 ms in favor of the candidate. Charging preparation,
key generation, evaluator setup and only two requests
moves its ratio to 0.9569. The benchmark demonstrates its
strongest gain when the model setup is reused.
[Replayed timing and material figures](../../benchmarks/batches-052-053-stories-ffn-comparison.json)

The real-output candidate passes with 0.289% aggregate
relative error and 2.356% worst-row error, compared with
0.211% and 1.973% for real factoring. Both satisfy the same
finite contract and return degree-one real output at level
zero and scale `2^34`. The terminal path's cheaper bank
belongs to the separate client-extraction contract.

## Decision and remaining comparison

Keep the candidate as a faster and cheaper evaluation
schedule for this fixed pretrained degree-ten block. It
uses the ordinary CKKS cryptosystem. Equal Q/P here aligns
the ordinary modulus comparison between the candidate and
real factoring. Both expose related evaluation keys and
practical joint security remains conditional. Uniform
ciphertext error, stronger real packing and repeated
encrypted layers remain open.

A follow-up plaintext screen of the already frozen
interpolants shows that degree eight can pass the original
whole-block gates on these positions, even though it
misses Batch 052's additional mesh requirement. Its
real and complex worst-row errors are 6.42% and 7.12%.
The degree-six interpolant fails both. Thus the timed
result settles the comparison at the same degree-ten
approximation. The most decisive next experiment is a
fresh held-out comparison with the degree-eight controls
and their shortest passing prefixes, before claiming a
win over independently tuned full-block CKKS.
[Gate-only diagnostic](../../benchmarks/batch-053-stories-ffn-gate-only.json)

## Verification

On macOS ARM64, `tools/verify.sh` passed with Lean 4.29.1,
Python 3.12.10, NumPy 2.3.5 and Go 1.25.2. The theorem
snapshot adds the frozen odd-power identity. Independent
nanoda checked 32,127 declarations with no errors. The
separate pretrained correctness trial, both timed encrypted
campaigns and independent model and cost replays passed
their stated gates. The P40 pilot keeps its recorded failure.

## Reproduction

Batch 052 captures the actual model and generates
`.check/b052/encrypted-fixture.json`. Build outside the
timing window and use fresh output paths for each run.

```sh
mkdir -p .check/b052
(cd experiments/quantized && GOMAXPROCS=2 go test -mod=readonly -p=1 -c \
  -o ../../.check/b052/quantized.test)
export MOLLU_STORIES_FFN_FIXTURE="$PWD/.check/b052/encrypted-fixture.json"
export MOLLU_STORIES_FFN_SOURCE_SHA256="$(cat experiments/quantized/stories_ffn_ckks_test.go \
  experiments/quantized/stories_ffn_factored_test.go | shasum -a 256 | cut -d' ' -f1)"
GOMAXPROCS=1 GOGC=100 MOLLU_STORIES_FFN_PREFIX=1 \
  MOLLU_STORIES_FFN_RECEIPT="$PWD/.check/b052/replay-prefix.json" \
  .check/b052/quantized.test -test.v -test.run '^TestStoriesFFNCKKSComparison$'
python3 -m experiments.stories_ffn_compare \
  | diff - benchmarks/batches-052-053-stories-ffn-comparison.json
```

The common-basis run uses `MOLLU_STORIES_FFN_PREFIX=0`.
The replay checks the archived same-binary receipts and
binds them to the original runner source hash and data.
Pass `--check-current-sources` to compare the files in the
current worktree as well.
Fresh direct timing runs produce different receipts.
The measured source and fixture identities, procedure,
exact primes, timestamps and sampler descriptions appear
in the raw JSON. Local Prune project panes were terminal
at preflight. Both timings ran without a formal isolation
reservation, and keep their diagnostic classification.
