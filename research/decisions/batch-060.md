# Batch 060 rebalancing saves the first square and misses the second

Moving roughly eleven bits from the terminal limb into the
retained basis makes the first projected square exact in all
three fields. Every raw projected fourth power then disagrees
in all 8,192 slots before relinearization. Freshly encrypting
the clear gate under the same key makes both powers exact in
each field. This control illustrates how much the incoming
ciphertext history matters. It requires the clear gate and
does not qualify as a noninteractive deployment.
[Frozen protocol](../batches/060-rebalanced-bgv-ffn.md) · [Raw receipt](../../benchmarks/batch-060-rebalanced-squares-m1max.json) · [Independent review](../reviews/batch-060-independent.md)

The centered physical phase difference after the first raw
square has logarithmic magnitude between 99.84 and 100.90
bits on the projected branch. Its fresh-gate counterpart is
between 53.73 and 53.83 bits. Both use the same retained
scale, exact target and centered-residue inspector. At the
fourth power the failed residues are nearly half the full
modulus. Those are modular diagnostics after a mismatch.
Reject this direct three-field scale-invariant profile under
the frozen endpoint shape. The full application, terminal
drops and performance comparison stayed gated.

The one-limb layout remains a qualifying *geometry* at
1,241,088 modeled coefficient bytes against 1,245,184 for
tightly packed CKKS. It has only a 4,096-byte margin before
codec and metadata costs. The exact modulus product QP is
below `2^214`. This is the ordinary-LWE screen. Evaluation-key
security, equivalent security across schemes and a deployed
latency result remain open. No terminal ciphertext was issued.
[Exact resource replay](../../benchmarks/batch-063-rebalanced-quantizer-check.json) · [Security guidelines, Table 5.2](https://cic.iacr.org/p/1/4/26/pdf)

Lean proves a sufficient bound for centered representatives
after two exact quotient operations. It combines the lifted
errors with `q2*q1−1` and preserves the scaled plaintext
congruence. The instantiated strict ratio is approximately
0.22420828. To use it, the full-basis output must already be
correct and its normalized phase and signed remainder bounds
must meet the hypotheses. The result leaves the observed
fourth-power error unchanged.
[Two-drop theorem](../../Mollu/BGVTerminalDrop.lean) · [Last-quantizer rejection](batch-063.md)

## Reproduction

Generate the frozen integer fixture using the Batch 057
protocol. Build from the recorded sources with no changes
to its shared helpers. Fresh key draws make raw error values
non-reproducible byte for byte. The archive replayer uses
the observed values and checks their exact integer geometry.
[Fixture instructions](batch-057.md#reproduction)

```sh
mkdir -p .check/b060
root="$PWD"
qgo="$root/experiments/quantized"
(cd "$qgo" && GOMAXPROCS=2 go test -mod=readonly -p=1 -c -o "$root/.check/b060/quantized.test")
digest="$(cat "$qgo/stories_ffn_rebalanced_bgv_test.go" \
  "$qgo/stories_ffn_smaller_bgv_test.go" "$qgo/stories_ffn_wide_bgv_square_test.go" \
  "$qgo/stories_ffn_wide_bgv_test.go" "$qgo/stories_ffn_field_jet_test.go" \
  | shasum -a 256 | cut -d' ' -f1)"
GOMAXPROCS=2 MOLLU_WIDE_BGV_FIXTURE="$root/.check/b057/wide-bgv-fixture.json" \
  MOLLU_REBALANCED_BGV_SOURCE_SHA256="$digest" \
  MOLLU_REBALANCED_BGV_RECEIPT="$root/.check/b060/rebalanced-replay.json" \
  .check/b060/quantized.test -test.v -test.run '^TestBatch060RebalancedBGVSquares$'
python3 -m experiments.rebalanced_bgv_replay | diff - benchmarks/batch-063-rebalanced-quantizer-check.json
```
