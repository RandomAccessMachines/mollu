# Decisions from Batches 123–127

One shared lookup now supplies two small coefficient fields to a
passing prepared encrypted multiplication. The same bundle misses
two rounding boundaries after folding eight heads. Advance the
stronger lookup bank only to a fresh, fixed-budget head-fold comparison.

| Batch | Decision |
| --- | --- |
| [123](../batches/123-small-field-products.md) | Keep field rounding and the split scale-metadata regression. Each decodes 24/24 at `p=65537`. The fresh matched invariant products also fail, so this experiment cannot isolate a transport-induced multiplication failure. [Raw](../../benchmarks/batch-123-small-field-products-raw.json) · [Superseded harness pilot](../../benchmarks/batch-123-scale-default-pilot.json) |
| [124](../batches/124-bundled-coefficient-fields.md) | Keep the coefficient layout that transports both fields with two rotations and two raises instead of four each. Every terminal coefficient and fresh native invariant control passes. Every transported invariant product fails, including with the five-digit lookup bank. [Raw](../../benchmarks/batch-124-bundled-fields-raw.json) |
| [125](../batches/125-linear-bundle-targets.md) | Stop seeking a smaller phase-error multiplier within the single exact rational phase and public integer scalar model. Lean proves that each reader pays at least the product of the two field primes. |
| [126](../batches/126-field-multiplication-carry.md) | Preserve the narrow `(113,257)` bundle with field-specific prepared RGSW. Both narrow arms pass all coefficients on 24/24 packets. The measured component takes 59.763 ms bundled and 116.607 ms separate, with paired median ratio 0.512276. Ordinary BGV, the wide bundle, and the shared pre-demultiplexed gap action fail their respective gates. [Raw](../../benchmarks/batch-126-field-operators-raw.json) |
| [127](../batches/127-prepared-field-value-dot.md) | Keep the separate fold with 48/48 final residues. Reject the three-digit bundle on this workload after 46/48 final residues, despite exact individual head words. Its 0.513218 paired ratio describes diagnostic runs with failures. [Raw](../../benchmarks/batch-127-prepared-field-value-raw.json) · [Exact replay](../../benchmarks/batch-127-prepared-field-value-replay.json) |

The two B127 misses are explained by signed phase errors that
accumulate to +0.52430 and −0.80136 field cells. Alternate
addition order alone leaves that representational error unchanged.
The five-digit bank lowered the peak terminal residual by about
5.6× in the separate B124 narrow diagnostic. Test whether that
reaches the **same** final residue gate in B127's eight-head
fold. Compare it with the original three-digit separate bank. Keep
the two field-specific prepared operands, token/feature contract,
and complete issued key costs fixed in scope. Charge the change
in rotation material separately. An output failure closes that
profile. Even a pass still needs a sufficiently wide CRT cover.

B127 pays 17,086,588 serialized request bytes for the prepared
four-feature cut and a reusable 124,125,320-byte key collection
in both arms. Preparation costs are measured separately. There
is no matched end-to-end win over the full B110 CKKS cut. The
CRT product 29,041 represents residues of the integer feature
outputs. It cannot recover any of the 24 sampled signed numerators.
The joint related-key transcript and an evaluator-side producer
of the prepared gap/value inputs remain open.

[Independent review](../reviews/batches-123-127-independent.md) · [Verification](../reviews/batches-123-127-verification.md) · [Continuation](../continuation.md)

## Reproduction

The extended tests use fresh cryptographic draws with pinned
public fixtures. The archived samples execute serially on Apple
M1 Max, macOS 27.2.1 arm64 and Go 1.25.2, without a cooperative
reservation. The captured durations are diagnostic process CPU.
These commands produce fresh receipts and validate them against
their source, fixture, and executable hashes. B127 emits both arms
even when the bundle misses its numerical gate.

```sh
mkdir -p .check/reproduce-field-bridge
(cd experiments/quantized && GOMAXPROCS=2 go test -mod=readonly -p=1 -c \
  -o ../../.check/reproduce-field-bridge/quantized.test)
while read -r batch test; do
  (cd experiments/quantized && env GOMAXPROCS=2 GOGC=100 GOMEMLIMIT=2000MiB \
    "MOLLU_B${batch}_FIXTURE=../../benchmarks/batch-102-categorical-cubic-fixture.json" \
    "MOLLU_B${batch}_RECEIPT=../../.check/reproduce-field-bridge/${batch}.json" \
    MOLLU_B127_VALUES=../../benchmarks/batch-109-modular-value-fixture.json \
    ../../.check/reproduce-field-bridge/quantized.test -test.run "^${test}$" -test.count=1 -test.v) || exit
  python3 -m experiments.stories_field_bridge "$batch" \
    --raw ".check/reproduce-field-bridge/${batch}.json" \
    --binary .check/reproduce-field-bridge/quantized.test || exit
done <<'ROSTER'
123 TestBatch123SmallFieldProducts
124 TestBatch124BundledFields
126 TestBatch126FieldOperators
127 TestBatch127PreparedFieldValueDot
ROSTER
python3 -m experiments.stories_field_bridge 127 --require-arm separate \
  | diff - benchmarks/batch-127-prepared-field-value-replay.json
```

The archived bundle gate exits nonzero with
`python3 -m experiments.stories_field_bridge 127 --require-arm bundle`.
Snapshotted arithmetic can be replayed without regenerating keys.
