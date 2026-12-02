# Batch 056 independent review

I recomputed the medians and exact paired ratios from the raw
integer nanoseconds. The matched blocked complex arm uses
216.612 ms median complete time, against 225.533 ms for
blocked real. Its paired ratio is 0.964706, a 3.53% decrease,
with favorable medians in each of four key blocks. This
misses the frozen 5% latency target. All three sampled arms
pass the same original-model and backend gates.
[Frozen comparison](../batches/056-matched-blocked-complex-ffn.md) ·
[Raw receipt](../../benchmarks/batch-056-stories-ffn-matched-blocked-m1max.json) ·
[Generated replay](../../benchmarks/batch-056-stories-ffn-matched-blocked-comparison.json)

## Identity and arithmetic

The fixture, profile and held-out trace hashes agree with the
released Batch 054 run. I verified the fixture and executable
hashes against the local files. Every arm has 8,192 slot
positions, 32 queries and all 64 requested output coordinates.
The output metadata has degree one, level zero and log scale
34. The ring degree is 16,384. All three arms use the same
seven ordered Q primes and `P=4503599627763713`, with
Galois rotations and relinearization capped as recorded.
The only cap difference between blocked real and blocked
complex is conjugation element 32767 at cap five and cap one,
respectively. Both complex arms have the same key manifest.

The real blocked path multiplies the blocked polynomial by U.
The complex blocked path uses the same helper to multiply
the antiderivative's odd factor by z. It inserts the even
quadratic term by public integer alignment before the last
rescale and can omit the real integration constant before
imaginary projection. In both helpers the ciphertext products
are the square, raw fourth power, high-block product and
final product. The fourth-power result splits into two
rescaled branches, giving five physical rescales and four
serial multiplication levels. The intended activation has
degree nine in either case. Depth three would bound the degree
by eight in the ordinary polynomial arithmetic model. The
public coefficient alignment and final-square term differ.
The operation counts match
for ciphertext products and rescales. The library complex
activation is a separate ablation.
[Blocked implementation](../../experiments/quantized/stories_ffn_blocked_eight_test.go) ·
[Qualification receipt](../../benchmarks/batch-056-stories-ffn-matched-blocked-gate.txt)

## Paired results and material

| Arm | Median complete latency | Serialized key bank | Median allocated bytes | Request and reply |
| --- | ---: | ---: | ---: | ---: |
| Blocked real F | 225.533 ms | 255,875,702 B | 41,530,176 B | 2,097,884 B |
| Library complex E | 228.107 ms | 246,437,750 B | 42,392,896 B | 2,097,884 B |
| Blocked complex E′ | 216.612 ms | 246,437,750 B | 38,901,560 B | 2,097,884 B |

Each arm uses a disjoint 32-row warmup and two timed requests
per key, covering the same 256 released positions. Every pair
has four timed requests in each relative order. The eight
timed requests per arm are grouped into four independent
keys. E′/F has block medians 0.970751, 0.952879, 0.964706 and
0.957724. Its candidate-first and candidate-second medians are
0.952879 and 0.967195. Charging setup and two requests gives
0.977042. The E′/E library ablation gives 0.950625, with equal
keys and wire bytes. It stays separate from the primary
threshold. E/F is 1.011310.

The blocked activation medians are 36.406 ms for F and
36.456 ms for E′. E′ omits the early split, spending 125.004 ms
in projection against 136.165 ms and adding 2.589 ms of late
real extraction. The 9,437,952-byte serialized key reduction
has the recorded conjugation-cap origin. Prepared public
diagonal bytes tie at 117,047,296. Allocated bytes measure
request churn, while the peak RSS is for the whole campaign.
The shared-host timing remains diagnostic.

The blocked real and complex arms have aggregate errors
0.6387% and 0.6976%, worst-row errors 6.629% and 7.167%,
and maximum backend residuals 1.57e-5 and 1.40e-4. These
support the frozen finite workload and expose a conditional
key-size advantage at matched arithmetic counts. The
cryptosystem and the scope of its security assumptions
remain ordinary CKKS.

```sh
python3 -m experiments.stories_ffn_matched_blocked_compare --check-current-sources \
  | diff -u benchmarks/batch-056-stories-ffn-matched-blocked-comparison.json -
```
