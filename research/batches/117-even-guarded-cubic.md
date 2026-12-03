# Batch 117 Guarded even-output cubic

Frozen 2026-12-03 KST at `e7e5a89` after the complete prepared
power schedule passed Batch 116. Test whether two fixed shorter
public LUT windows preserve every useful even coefficient. Reuse
the unmodified Batch 116 output schedule and source and prepared
GGSW parameters. The full-width control uses that same schedule.
[Prepared cubic and full-width gate](116-prepared-cubic.md)

The modulo-`2^59` carrier has six base-`2^10` coordinates.
`P01` holds the two scaled low coefficient functions
`512³ a0`, `512² a1` in adjacent even and odd positions. Its
lowest plane is structurally zero in both interventions.
`P23` holds adjacent `512 a2`, `a3`. In the guarded arm
retain indices below five in `P01` and below four in `P23`.
Physically omit the zero first plane and every dropped top
plane. Compare 11 versus eight blind rotations and 44 versus
37 external products per encrypted head. A coordinate omitted
at position `k` leaves the signed fractional tail `−m/B^k`
in digit `k`. For the even-output error envelope, the low
terms contribute `|512³ a0|/B^5` and the absolute digit sum
of `G` times `|512² a1|/B^5`. The high terms contribute the
absolute digit sums of `G²` and `G³` times `|512 a2|/B^4`
and `|a3|/B^4`, respectively. These terms bound noiseless
tails only. An odd output can instead see different terms
and need a larger guard.

Use two fresh key draws, each with all six probes in this
fixed order: `witness:5:113:0`, `model:259:421:2`,
`model:169:160:0`, `model:416:457:1`, `edge:-1024:1`,
and `limit:4864`. Reuse the archived Batch 102 public
gap words except for the Batch 107 witness from Batch 111.
Within each packet both arms share the same address ciphertext,
rotation bank and actual prepared gap-power GGSW ciphertexts.
Alternate the first arm by probe and draw. Both arms are
prewarmed. Time rounding and lookup, and the three product
branches separately. Report issuance, key bytes, process CPU
and allocation. Keep raw failures and validate all decoded
output coefficients against the Batch 116 clear expression.
Accept the guarded even-output cut only if the maximum address
displacement stays within ten and every even coefficient,
including coefficient zero, matches the exact target in all
twelve measurements in both arms. Record odd mismatches
and full-ring residuals without conflating the two contracts.

The evaluation still starts from the same three fresh prepared
GGSW digit groups and stops at an even-graded exact cubic. The
source and power-preparation security contract, encrypted value
product, consumer representation, and comparable security and
full-system cost for stock CKKS remain separate.

## Outcome

Both arms matched all 1,024 useful even coefficients in each
of 12 fresh paired packets. The maximum address displacement
was five. The full-width arm also matched every odd
coefficient. The guarded arm matched the whole ring in six
packets and had 4,096 odd mismatches in total. Its peak cell
residual over the ring was above four digit units, compared
with `0.03993` at coefficient zero. This outcome validates
the specified even output and rejects full-ring substitution.

| Quantity per prepared head | Full tiles | Guarded tiles |
| --- | ---: | ---: |
| Lookup rotations | 11 | 8 |
| External products | 44 | 37 |
| Median lookup CPU | 305.304 ms | 222.103 ms |
| Median product CPU | 3.417 ms | 2.890 ms |
| Median total CPU | 308.755 ms | 225.024 ms |
| Median product allocated bytes | 1,017,296 | 1,017,296 |

The median of the guarded/full CPU ratios paired by packet
and key draw was `0.728753`, a 27.12% diagnostic reduction
for the same even-output cut. Each pair used the same
`123,863,080`-byte rotation bank and `1,966,400` bytes of
per-packet prepared powers. Power issuance cost `9.756 ms`
median process CPU and is shared outside both online times.
The independent arithmetic replay verifies the selected
digit phases, all public supports and operation counts, and
bounds the measured roster's noiseless even tail by
`8,937,056,321,536 / 1,125,899,906,842,624` digit units.
The eight-head sum from these head timings is a projection,
not a measured attention output or system comparison.
[Paired raw results](../../benchmarks/batch-117-guarded-cubic-raw.json) · [Arithmetic replay](../../benchmarks/batch-117-guarded-cubic-replay.json)

```sh
mkdir -p .check/b117
(cd experiments/quantized && GOMAXPROCS=2 go test -mod=readonly -p=1 -c -o ../../.check/b117/quantized.test)
(cd experiments/quantized && GOMAXPROCS=2 GOGC=100 GOMEMLIMIT=2000MiB \
  MOLLU_B117_FIXTURE=../../benchmarks/batch-102-categorical-cubic-fixture.json \
  MOLLU_B117_RECEIPT=../../.check/b117/reproduction.json \
  ../../.check/b117/quantized.test -test.v -test.run '^TestBatch117GuardedCubic$')
python3 -m experiments.stories_guarded_cubic --raw .check/b117/reproduction.json \
  --binary .check/b117/quantized.test
python3 -m experiments.stories_guarded_cubic | diff - benchmarks/batch-117-guarded-cubic-replay.json
```
