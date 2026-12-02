# Batch 059 smaller fields restore fresh decoding and still lose the first square

The three smallest admissible batching fields in the frozen
design cover the same 115-bit integer output range. Their
product is `27872980479917326041847741331931137`. The preceding
three-largest eligible fields cannot cover that range. The
independent Go arithmetic reconstructs all 2,048 checked clear
centered outputs. Fresh zero, fresh input, full-level input
and both projected branches are exact in each field. Each
first encrypted scale-invariant square disagrees in all 8,192
slots. The single-limb fresh support bound also fits for these
smaller fields because `q0 > 40T` and the sampler has `|E| ≤ 19`.
The actual pipeline still fails in the nonlinear evaluation.
[Frozen protocol](../batches/059-smaller-bgv-fields.md) · [Raw CPU receipt](../../benchmarks/batch-059-stories-ffn-smaller-bgv-m1max.json) · [Independent review](../reviews/batch-059-independent.md)

All three lanes share the same public Q/P profile and have
independent secrets. Here `log₂(QP)≈199.00`. The initial and
retained reply Q arrays each have three limbs. With the invalid
reply, the actual combined native serialized size is 2,361,396
bytes including all six ciphertexts. The bank totals 117,992,946
bytes. Ideal strict floors for one, two and three hypothetical
exit limbs are 1,234,944, 1,474,560 and 1,720,320 bytes. The
one-limb scenario is just 10,240 bytes below the matched CKKS
floor. These profiles failed before the optional exit drop.
No usable encrypted output or latency improvement follows.
[Replay with exact modulus products](../../benchmarks/batches-057-059-bgv-replay.json) · [Passing CKKS control](batch-056.md)

Reject this smaller-field allocation. It puts 61 bits in the
output prime and approximately 39 in each auxiliary Q limb.
A single alternative with a smaller terminal prime can move
needed headroom into the first two squares while keeping the
strict endpoint budget and a conditional terminal rounding
margin. Test both raw squares under that allocation before
launching a full comparison. Close the direct small-field path
under that remaining layout if its second square still fails.

## Verification

`tools/verify.sh` passed locally on the Apple M1 Max running
Darwin 27.2.0 ARM64 with Lean 4.29.1, Go 1.25.2, Python 3.12.10
and NumPy 2.3.5. The gate replayed the theorem statements and
axiom inventory, the exact archived BGV evidence, 66 Python
tests and both Go suites. The pinned independent nanoda run
checked 32,458 declarations with zero errors. The three separate
opt-in encrypted executions generated the raw Batch 057–059
observations. The source audit and exact replays verified their
recorded outcomes. The numerical fixture and its receipt also
reproduced byte for byte under the declared local environment.

## Reproduction

Use the Batch 057 fixture and build from the combined source.
[Fixture and build](batch-057.md#reproduction)

```sh
qgo="$PWD/experiments/quantized"
digest="$(cat "$qgo/stories_ffn_smaller_bgv_test.go" \
  "$qgo/stories_ffn_wide_bgv_test.go" "$qgo/stories_ffn_field_jet_test.go" \
  | shasum -a 256 | cut -d' ' -f1)"
GOMAXPROCS=2 MOLLU_WIDE_BGV_FIXTURE="$PWD/.check/b057/wide-bgv-fixture.json" \
  MOLLU_SMALLER_BGV_SOURCE_SHA256="$digest" \
  MOLLU_SMALLER_BGV_RECEIPT="$PWD/.check/b057/smaller-fields-replay.json" \
  .check/b057/quantized.test -test.v -test.run '^TestBatch059SmallerBGVFields$'
```
