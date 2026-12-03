# Batch 105 encrypted packed odd CKKS gap gate

Frozen on 2026-12-03 KST at `1b6d2f2`, before compiling or running
either encrypted arm. Exercise the pinned Lattigo v6.2.0 polynomial
vector evaluator on the archived odd degree-47 per-head fit. Keep
the Batch 089 degree 32,768, exact 21-element Q chain, single P,
and output scale `2^34`. Start at Q19 with the gap already supplied
and normalized by that head's archived radius. Measure the stock
odd schedule and actual precision on all four archived Batch 097
model pairs, with all eight heads per pair. One real value occupies
every slot `head + 8·feature` in the original per-head arrangement,
and all 16,384 physical slots repeat this eight-head pattern.
[Archived polynomial](089-two-token-logit-lookup.md) · [Modeled stock comparator](095-factored-gap-control.md) · [Scale diagnosis](../reviews/batch-095-independent.md)

Set `IsOdd=true`, `IsEven=false`, and use the polynomial-vector
constructor's eager power basis. The nominal arm encodes at
`2^34`. The tuned arm chooses the positive 32nd root of
`2^34·Q19^16·Q18^8·Q17^4·Q16²·Q15`, computed from integers with
256-bit big-float square roots before the final CKKS scale
conversion. This pins the ideal rescaled `T32` scale to `2^34`
under the five successive eager squares at Q19 to Q15. The
tuned input formula is fixed before the run. Both evaluations
target the unchanged metadata scale and active output level Q13.
Preserve any evaluator error, missed level or scale and numerical
failure in the receipt. [Pinned evaluator](https://github.com/tuneinsight/lattigo/blob/v6.2.0/circuits/ckks/polynomial/polynomial_evaluator.go) · [Pinned power ladder](https://github.com/tuneinsight/lattigo/blob/v6.2.0/circuits/common/polynomial/power_basis.go)

Use one fresh shared key and one Q20-cap relinearization bank,
with no evaluation rotation keys at this cut. For each pair and
arm, freshly encrypt the same exact fixture gap words at that
arm's input scale. Warm each arm once on the first pair and then
measure one evaluation per arm per pair. Alternate arm order by
pair. Count exposed ciphertext products, explicit and fused
relinearizations, coefficient products and rescale calls, with
the active input and output levels. The timer contains only the
stock polynomial evaluator with lightweight method counters.
Key setup, gap encoding and encryption, decryption, and accuracy
analysis are outside it. This paired local CPU diagnostic is
neither a complete workload nor a dedicated timing campaign.

Independent clear Chebyshev values from the exact dyadic input
and the fixture's original centered sigmoid are separate reference
targets. Read every physical output slot. Record its errors
relative to both references, and apply the fixture's existing
head-difference projection weights to the decrypted eight-head
errors. Check the original `5e-4` feature threshold across the
repeated replicas. Preserve the most extreme decoded heads and
the exact fixture and fit digests. This projection is a trusted
numerical diagnostic. Actual encrypted values, `W_O`, the common
ingress dot at the tuned scale, and continuation through level
11 are outside this gate-only run. Concrete security and whole
workload superiority require separate evidence.

## Observed qualification

All eight evaluations reached Q13 and `2^34` with the expected
batched, NTT, degree-one layout. The nominal input scale lets the
last eager square collapse even though the reported output scale
returns to `2^34`. The fixed tuned scale is `2^35.02835980456`,
and the five logged rescale levels and scales match the formulas.

| Actual Q level | Power | Nominal log₂ scale | Tuned log₂ scale |
| --- | --- | ---: | ---: |
| 18 | T₂ | 31.943418 | 34.000137 |
| 17 | T₄ | 29.886181 | 33.999620 |
| 16 | T₈ | 25.772973 | 33.999851 |
| 15 | T₁₆ | 17.546540 | 34.000297 |
| 14 | T₃₂ | 1.092486 | 34.000000 |

| Public pair | Nominal trusted feature peak | Tuned trusted feature peak |
| --- | ---: | ---: |
| 425,259 | 20.656429 | 4.447487e−5 |
| 282,421 | 26.933701 | 7.393082e−5 |
| 478,375 | 0.955631 | 4.875976e−6 |
| 427,172 | 21.926989 | 6.626815e−5 |

The nominal arm misses the feature threshold on every sampled
pair. The tuned arm passes all four and its largest decrypted
head error against the actual dyadic-input Chebyshev fit is
`8.010e-6`. Its largest head error against the fixture's centered
sigmoid is `1.135e-4`. Thus the tuned stock evaluator supplies an
encrypted gate comparator at the stated boundary. The trusted
contraction uses the same archived head weights and measures every
replica. The replay independently recomputes the clear fit via
Clenshaw and verifies each recorded maximizing replica witness.
[Native receipt](../../benchmarks/batch-105-packed-odd-gap-raw.json) · [Replay](../../benchmarks/batch-105-packed-odd-gap-replay.json)

The actual stock evaluator exposes 13 ciphertext products, 24
public coefficient products, 11 relinearizations and 14 rescales.
The active relin levels are `19,18,17,16,15,18,17,17,15,15,14`,
as predicted by Batch 095 after removing the final value product.
These active levels charge 233,832,448 modeled singleton gadget
words. The serialized size of the one Q20-cap relinearization
key is 242,229,472 bytes. Key generation, serialized bank size,
logical gadget-word counts and per-evaluation allocation describe
separate quantities.

The tuned evaluator's median process CPU time is 2.344707 s
per gate on macOS ARM64 with Go 1.25.2, `GOMAXPROCS=2` and
`GOGC=100`. The four tuned diagnostic allocations range from
162.486 to 163.814 decimal MB. The four nominal outputs are
numerically invalid, so their similar times do not define a
competing feasible schedule. Actual upstream production of the
new Q19 input scale, valid encrypted value multiplication and
the level-11 ordinary successor remain qualification targets.
[Independent check](../reviews/batch-105-independent.md)

## Reproduction

```sh
mkdir -p .check/b105
(cd experiments/quantized && GOMAXPROCS=2 go test -c -o ../../.check/b105/quantized.test .)
(cd experiments/quantized && GOMAXPROCS=2 GOGC=100 GOMEMLIMIT=2500MiB \
  MOLLU_B105_B089=../../benchmarks/batch-089-two-token-lut.json \
  MOLLU_B105_FIXTURE=../../benchmarks/batch-097-interleaved-cubic-fixture.json \
  MOLLU_B105_RECEIPT=../../.check/b105/fresh.json \
  ../../.check/b105/quantized.test -test.v -test.run '^TestBatch105PackedOddGap$')
python3 -m experiments.stories_odd_gap_gate \
  --verify benchmarks/batch-105-packed-odd-gap-replay.json
```
