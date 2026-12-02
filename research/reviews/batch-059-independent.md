# Batch 059 independent review

The smaller plaintext fields pass both fresh level-zero probes and the
encrypted affine maps in all three lanes. Each lane first fails at the
combined scale-invariant square and relinearization, with 8,192 of 8,192
residues wrong. The pipeline therefore stops at its precision gate.
The diagnostic continues to record the failed later stages. Terminal
rescale tests and encrypted CRT recovery are conditional on exact output
and were skipped. No comparative runtime or resident-memory result follows.
[Frozen protocol](../batches/059-smaller-bgv-fields.md) ·
[Raw observations](../../benchmarks/batch-059-stories-ffn-smaller-bgv-m1max.json)

## Exact capacity and implementation

I independently evaluated the first 32 rows using signed integer Horner
evaluation at a common coefficient denominator. Each final dot product
divided exactly by its recorded denominator and per-coordinate content.
After subtracting the frozen centers, all 2,048 integers agreed with the
fixture. This validates the clear reference independently of Go's compiled
field evaluator.
[Fixture receipt](../../benchmarks/batch-057-stories-ffn-wide-bgv-fixture.json) ·
[Shared Go circuit and residue oracle](../../experiments/quantized/stories_ffn_wide_bgv_test.go)

The archived centered width is 27,872,944,611,470,220,518,644,996,847,955,385.
The integer ceiling of its cube root is 303,198,897,144. I scanned the
order-16,384 grid from there and checked the two eligible predecessors by
trial division, including coprimality with the public denominators,
output contents and exposed Q/P. For a fixed largest prime, the two largest
eligible predecessors maximize the three-prime product. The largest
eligible maximum below 303,199,191,041 is 303,198,994,433. Its best product
is 27,872,939,813,203,847,664,748,661,715,189,761, below the required width.
The frozen triple's product is 27,872,980,479,917,326,041,847,741,331,931,137.
This proves minimality of its largest prime within the declared capacity
search. It gives a capacity statement for the archived cohort and a fixed
public center.
[Width witness](../../benchmarks/batch-055-stories-ffn-exact-width.json) ·
[Three-lane runner](../../experiments/quantized/stories_ffn_smaller_bgv_test.go)

The realized ordered Q primes are 2305843009208795137, 549755731969 and
549756026881. Their actual unsigned bit lengths are 61, 39 and 40. The
auxiliary prime is 1152921504606830593. The exact QP product is
803469213692595958493812612169231106426292313572070361858049, with
log₂(QP) approximately 199.000000344. Each of three independent lane
keys exposes 24 Galois keys and one relinearization key at Q cap 2.
Their serialized banks total 117,992,946 bytes. This parameter disclosure
supports the ordinary-LWE screening check. Joint related-key security
and security matching to the larger CKKS ring remain open.
[Public parameter screen](https://cic.iacr.org/p/1/4/26/pdf)

## First failure

The three keys use one shared public 32-query fixture with fresh
cryptographic draws. The recorded full-level stages all retain Q level 2
and the expected scale `−Q mod T`. The largest centered coefficient phase
difference at the gate is about 2^56.45 to 2^56.55, and at the square
about 2^105.85 to 2^106.16. Multiplying each recorded square difference
by its T gives 31.73 to 39.46 times the active Q. These finite modular
diagnostics explain the loss of the small centered representative needed
by the decoder and place no upper bound on an unwrapped error. The
recorded narrow-field square combines tensoring with relinearization.
Batch 058 isolates tensoring before relinearization for the wider fields
and observes a second-square failure even after a fresh gate reset.
Small fields therefore remove the sampled fresh one-limb defect, while
the tested three-field pipeline still fails at its first product.
[Wide-field tensor ablation](batch-058-independent.md) ·
[Pinned scale-invariant evaluator](https://github.com/tuneinsight/lattigo/blob/v6.2.0/schemes/bgv/evaluator.go)

## Transport

Each recorded three-limb request or reply has 393,216 coefficient bytes
and 350 bytes of native-format overhead. The fastest real-output Batch
056 CKKS arm uses two degree-one ciphertexts at N=16,384, with seven
input limbs and one output limb. Both comparisons account for 32
queries and all 64 outputs.
The BGV gate additionally requires exact recovery of the integer program.
[CKKS raw receipt](../../benchmarks/batch-056-stories-ffn-matched-blocked-m1max.json) ·
[CKKS accounting](../../benchmarks/batch-056-stories-ffn-matched-blocked-comparison.json)

| Configuration | Native coefficient bytes | Native bytes with metadata | Strict coefficient packing |
|---|---:|---:|---:|
| Batch 056 blocked complex CKKS | 2,097,152 | 2,097,884 measured | 1,245,184 |
| Batch 059 three exit limbs | 2,359,296 | 2,361,396 measured on failed output | 1,720,320 |
| Batch 059 two exit limbs | 1,966,080 | 1,968,180 projected | 1,474,560 |
| Batch 059 one exit limb | 1,572,864 | 1,574,964 projected | 1,234,944 |

Shortened native totals project the observed constant metadata size.
Strict packing counts the actual ordered prime widths and omits metadata
and codec runtime. Only the hypothetical one-limb exit beats the tight
CKKS comparator, by 10,240 bytes or 0.82%. A smaller evaluation bank on
this failed profile cannot establish a deployment advantage.

## Reproduction and decision

Reviewed the recorded Darwin ARM64 execution with Go 1.25.2, Lattigo
6.2.0 and GOMAXPROCS=2. I recomputed the hashes of the archived receipt,
retained fixture, ordered three-source bundle, and retained executable.
The driver records a declared source hash and independently hashes its
executable. The retained files verify these digests. A fresh encrypted
evaluation was outside this independent artifact replay.

```sh
ffn_sources=experiments/quantized
cat "$ffn_sources"/stories_ffn_smaller_bgv_test.go \
  "$ffn_sources"/stories_ffn_wide_bgv_test.go \
  "$ffn_sources"/stories_ffn_field_jet_test.go | shasum -a 256
shasum -a 256 .check/b057/quantized-smaller.test \
  .check/b057/wide-bgv-fixture.json \
  benchmarks/batch-059-stories-ffn-smaller-bgv-m1max.json
```

| Artifact | SHA-256 |
|---|---|
| Ordered source bundle | `35dc412b71042283e625d66200399be125a62dc7cdac1da375b4dc64a1073035` |
| Executable | `a3507ebe8f960644c108bd3a34df3d8f6f3cdc5943264274072fe3ed0808a8ca` |
| Fixture | `35b657333782cc65b50229b6a8849332b440e157eef5ff1831e65e551a72519f` |
| Raw receipt | `41697d6ada8b2bd63d0df7a0d22b034eac795fcfcf50c2980f588d7aa4783767` |

Reject the frozen three-field profile for this FFN. The clear arithmetic
and capacity minimum survive. The failed first product blocks a fair
latency comparison and a terminal compression test. The related-key
assumptions, unconditional precision, and other exact representations
remain research questions.
