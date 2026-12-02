# Batch 058 the square fails before relinearization

Each of the two fields and both frozen profiles uses the same
actual gate for its raw degree-two tensor, relinearization and
scheduled rescale sequence. All four projected gates decrypt
exactly before the first square. The raw square already disagrees
in all 8,192 slots in all four cases. The retained profile's raw
tensor includes the stock scale-invariant basis extension and
quantization. Later relinearization and rescaling cannot explain
the first observed error. The degree-two decryption diagnostic
tests the complete tensor phase, including the `s²` term.
[Frozen ablation](../batches/058-wide-bgv-square-isolation.md) · [Raw CPU receipt](../../benchmarks/batch-058-wide-bgv-square-ablation-m1max.json) · [Independent review](../reviews/batch-058-independent.md)

Replacing the gate with freshly encrypted clear slots makes the
first square pass through its scheduled operations in all four
cases. Each raw fourth-power tensor then fails in all slots. The
reset changes the phase history and assumes trusted knowledge of
the full gate. It isolates a large effect from the incoming phase
and leaves a second tensor boundary that a thinner key switch or
input projection would still meet. Centered phase-difference
norms after failure are modular diagnostics. The decoded residues
include multiplication by T before centering. A physical phase
residual smaller than `Q/2` alone gives no correctness guarantee.

Reject fixing either frozen profile by terminal rounding alone.
Keep tensoring, input phase and quantization as the discriminating
investigation. Different plaintext widths change all of these
costs, so test the same integer release over three smaller fields
under a fixed tighter wire constraint before changing the program.
[Three-field test](batch-059.md)

## Reproduction

Use the generated fixture and build command from Batch 057.
Run from the repository root and supply a fresh receipt path.
[Fixture and build](batch-057.md#reproduction)

```sh
qgo="$PWD/experiments/quantized"
digest="$(cat "$qgo/stories_ffn_wide_bgv_square_test.go" \
  "$qgo/stories_ffn_wide_bgv_test.go" "$qgo/stories_ffn_field_jet_test.go" \
  | shasum -a 256 | cut -d' ' -f1)"
GOMAXPROCS=2 MOLLU_WIDE_BGV_FIXTURE="$PWD/.check/b057/wide-bgv-fixture.json" \
  MOLLU_WIDE_SQUARE_SOURCE_SHA256="$digest" \
  MOLLU_WIDE_SQUARE_RECEIPT="$PWD/.check/b057/square-ablation-replay.json" \
  .check/b057/quantized.test -test.v -test.run '^TestBatch058WideBGVSquareIsolation$'
```
