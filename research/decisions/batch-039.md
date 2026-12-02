# Batch 039 reject the signed BatchBoot profile for shallow inference

One coefficient-packed ciphertext carried two dependent affine
maps and the five-bit signed activation without any intermediate
decryptions. All 12 native evaluations passed four checkpoints
of 2,048 coefficients each. The largest final phase error over
the timed trials was 0.095877 integer score units before exact
rounding. The two CKKS controls evaluated the same eight returned
scores per query. The original scale-`2^31` profile recorded a
64-query complex error of 0.316544 and failed the 0.25 gate. The
independently fixed scale-`2^34` fallback passed its timed and
warmup checks. Its maximum timed complex errors were 0.022176
at 16 queries and 0.044895 at 64.
[Frozen protocol and fallback](../batches/039-batchboot-signed-halo.md) ·
[Original CKKS failure](../../benchmarks/batch-039-ckks-delta31-failure.txt) ·
[Passing CKKS receipt](../../benchmarks/batch-039-ckks-delta34-macos-arm64.json)

| Queries | Native median online | Passing CKKS median online | Native / CKKS process CPU |
| ---: | ---: | ---: | ---: |
| 16 | 8.738 s | 49.844 ms | 175.05× |
| 64 | 8.723 s | 49.912 ms | 174.56× |

The macOS ARM64 runs were serial and unreserved. Native used two
issued key sets and four measured spans per width. CKKS issued
two key sets per width and supplied eight measured spans per
width. The profiles have different warmups, implementations and
security assumptions. Native affines cost about 21 microseconds
each, and the bootstrap dominates the complete time. CKKS does
one shared degree-17 activation and an optimized pair of affine
maps. The observed gap rejects the combined native profile for
this shallow graph. It gives no comparison of repeated
bootstrapping or differently structured models.
[Native receipt](../../benchmarks/batch-039-batchboot-signed-macos-arm64.json) ·
[Exact aggregation of receipts](../../benchmarks/batch-039-signed-comparison.json)

| Storage measure | Native | CKKS |
| --- | ---: | ---: |
| Consumed key coefficient payload | 41,189,376 B | 27,525,120 B |
| Input and output coefficient payload per batch | 65,536 B | 917,504 B |
| Whole-process peak RSS observed across setups and samples | 382,304,256 B | 104,792,064 B |

The native counts are actual writes of arrays, using a fixed
layout and a discard sink. The CKKS codec wrote 27,530,102 B
for keys and 918,220 B for ciphertexts including headers. The
raw coefficient-byte saving amortizes native key overhead
after 17 same-width batches with one resident bank. This counts
key and I/O bytes only. Online cost and measured peak process
memory each favor CKKS by a wide margin.

## Verified scope and continuation

Two eight-tap negative shifts on the coefficient ring need a
22-word block to keep eight useful final outputs in this layout.
The clear oracle checked all 6,561 ternary queries. A block of
length 21 changes the last output of an all-zero row from zero
to minus one when the next row starts at minus one. The
native path provisions 89 radix-four digits with seven freshly
sampled spectra per digit plus 11 repacking keys. The source
gap support remains confined and the related-secret transcript
remains unestimated. Ordinary CKKS with the fallback primes
has a larger ciphertext modulus than the original control,
about 240 bits including P at degree 8,192. Equivalent security
is unresolved for the compared profiles.
[Clear oracle](../../benchmarks/batch-039-signed-halo-exact.json) ·
[Independent review](../reviews/batch-039-signed-halo.md)

The destination still holds the whole torus polynomial, including
junk outputs outside the eight returned words. The measured
release contract assumes one client supplied all queries with
known weights. Selective or cross-tenant release and return to
the source key would need additional accounting. Repacking
could duplicate the eight active intermediate words and
shorten each input block from 22 to 15. The measured bootstrap
cost gives no reason to pursue that local optimization for
shallow adoption. Compare leveled exact arithmetic with CKKS
on a trained classifier instead of extending this fixture.
[Next experiment](../batches/040-centered-integer-classifier.md)

~~~sh
python3 -m experiments.batchboot_signed --exact \
  | diff - benchmarks/batch-039-signed-halo-exact.json
python3 -m experiments.batchboot_signed --compare \
  benchmarks/batch-039-batchboot-signed-macos-arm64.json \
  benchmarks/batch-039-ckks-delta34-macos-arm64.json \
  | diff - benchmarks/batch-039-signed-comparison.json
python3 -m experiments.batchboot_signed \
  .check/b037/batchBoot.zip .check/replay-b039-native
(cd experiments/quantized &&
 GOGC=100 GOMAXPROCS=1 MOLLU_CKKS_039_LOG_SCALE=34 \
 MOLLU_CKKS_039_RECEIPT="$PWD/../../.check/replay-b039-ckks.json" \
 go test -mod=readonly -p=1 -count=1 -v -run '^TestBatch039SignedCKKSComparison$')
~~~
