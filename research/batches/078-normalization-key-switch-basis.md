# Batch 078 change the special basis at the normalization boundary

The composed profile failed its encrypted prefix at both native
scale and factor 64. Before collecting another target-ring run,
freeze a controlled RNS special-basis change. Use the factor-64
circuit, the actual position-zero pretrained predecessor, the same
ring and ordered Q prefixes, the same raw ciphertext within each
pair, and the same secret. Compare the original `P0 =
4503599627763713` to the two-prime basis with
`P1 = 4503599626321921`. Build each rotation and relin bank on
its own special basis. With two P limbs the pinned decomposition
uses two Q primes per digit. Retain the same rotation schedule,
factor 64, moduli removed per stage, domain fits and output gate.
[Previous profile](076-scale-balanced-first-layer.md) · [Native CKKS BSGS](https://github.com/tuneinsight/lattigo/blob/v6.2.0/circuits/common/lintrans/lintrans_evaluator.go) · [RLWE gadget product](https://github.com/tuneinsight/lattigo/blob/v6.2.0/core/rlwe/evaluator_gadget_product.go)

The test isolates the encrypted predecessor through its real
normalized level-six handoff. Run full physical accuracy gates at
every checkpoint for `1,304,340,0,64,128,256,511`, with two fresh
key draws. Preserve failures from either arm and report the first
failing stage in circuit order. A candidate must stay within
`5e-4` at all selected checkpoints to continue to a composed test.
Record actual key and prepared coefficient bytes. This is a
precision test. Existing campaign timing is disallowed for both
the failing factor-64 profile and this experiment's open target.

The proposed mechanism changes the key-switch rounding budget
without changing the plaintext schedule. Two P primes also changing
the digit decomposition can lower high-cap key payload. The
comparison changes public auxiliary modulus exposure by 52 bits
and potentially samples per key. It leaves concrete joint security
open. A successful result permits a separate same-secret, Q-only
handoff test with the original one-prime FFN. The downstream key
inventory must then include material for both bases.

## Reproduction

Use the pinned Batch 074 composition fixture and a fresh receipt
path. The command preserves per-slot failures as checked errors,
with a null error and a failed checkpoint for nonfinite values.
The test can finish successfully at the process level even when
both bases miss qualification. Its qualification results are the
`pass` fields and first failing stages in the receipt.
[Fixture contract](074-first-layer-refit.md) · [Paired backend](../../experiments/quantized/stories_first_layer_wide_p_test.go)

```sh
mkdir -p .check/b078
(cd experiments/quantized && GOMAXPROCS=2 go test -mod=readonly -p=1 -c -o ../../.check/b078/quantized.test)
src=experiments/quantized
basis_digest=$(cat "$src"/stories_first_layer_wide_p_test.go "$src"/stories_first_layer_prefix_test.go \
  "$src"/stories_first_layer_campaign_test.go "$src"/stories_ffn_inherited_test.go \
  "$src"/stories_ffn_inherited_campaign_test.go "$src"/stories_ffn_ckks_test.go \
  "$src"/stories_ffn_real_ci_test.go "$src"/circuit_ckks_test.go "$src"/go.mod "$src"/go.sum \
  | shasum -a 256 | cut -d' ' -f1)
GOMAXPROCS=1 GOGC=100 MOLLU_B078_SOURCE_REVISION=$(git rev-parse HEAD) \
  MOLLU_B078_SOURCE_SHA256=$basis_digest \
  MOLLU_STORIES_FFN_FIXTURE="$PWD/.check/b075/composition-fixture.json" \
  MOLLU_B078_RECEIPT="$PWD/.check/b078/target-prefix.json" \
  .check/b078/quantized.test -test.run '^TestBatch078FirstLayerWideP$' -test.v
```

## Result

Both bases executed all sixteen requests, across two independently
drawn secrets, and qualified zero. Each pair reused one exact input
ciphertext and matched its size and hash after both evaluations. The
16,384 physical slots were checked at each checkpoint. In either
basis, fourteen requests first breached the gate at attention
normalization and two first breached it at FFN normalization.
All sixteen failed FFN normalization and the retagged level-six
handoff in each arm. The experiment stopped at the predecessor.
[Raw paired observations](../../benchmarks/batch-078-first-layer-prefix.json)

| Checkpoint | One-prime max error | Two-prime max error |
| --- | ---: | ---: |
| Attention energy coordinate | 4.490e-6 | 4.303e-6 |
| Attention normalized | 0.002490 | 0.002560 |
| Attention residual | 0.000335 | 0.000255 |
| FFN energy coordinate | 0.000235 | 0.000239 |
| FFN normalized | 0.016573 | 0.017668 |
| Q-only handoff in semantic units | 0.016573 | 0.017668 |

The one-prime and two-prime banks each had eight Galois keys
capped at level 13, six capped at level 18 and one relinearization
key capped at level 19. Their native RNS digit counts were
`14, 19, 20` and `7, 10, 10` at those respective caps. The
serialized size of the realized predecessor bank fell from
`2,296,463,910` to `1,245,752,934` bytes, a 45.75% reduction.
Prepared coefficient bytes increased from `251,658,240` to
`268,435,456` as the attention transform added its second P limb.

This rejects changing the special basis alone for the frozen
factor-64 profile and 5e-4 contract. Both scalar energy checkpoints
met the gate. The rejections already occur during normalization,
before the FFN weights or output placement. Separate the scalar
polynomial or its scale geometry from the key-switch basis
in the next experiment.
