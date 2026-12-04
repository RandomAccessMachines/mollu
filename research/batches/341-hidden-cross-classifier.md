# B341 a learned hidden interaction fits the field and misses held utility

The selected hidden interaction does not earn an encrypted run. Its held loss improves only 0.931% against the equally refitted diagonal head, with six fewer correct classifications. It is 6.909% worse on the frozen loss than the strongest score-only control. The F12 integer words fit the BGV field in both proposed layouts. The failure is held model utility. Preserve the B322 measured classifier at its original trained-model and output boundary. [Frozen screen](341-hidden-cross-classifier-spec.md) · [Exact receipt](../../benchmarks/batch-341-hidden-cross-classifier.json)

The two refitted heads consume the same ten centered integer hidden words with unit 32. The diagonal head uses each hidden word and its square. Its competitor adds one hidden cross term at the same second nonlinear layer. All 45 unordered pairs and the common five ridge strengths were fitted on the same 3,058 rows and compared by rounded validation loss on 765 rows. Each winner was fixed before inspecting any of the 1,797 held rows. Exact Schur updates solve the added-feature system, and the selected solutions agree with the unrounded normal equations. The final coefficient rounding keeps the score unit at 4096. The diagonal chooses ridge 4. The cross head chooses ridge 1 and indices [5,8] with four nonzero cross taps (−1, −2, +1, +1). [B046 original model and split](046-learned-two-stage.md) · [B336 score-only control](336-live-score-calibration.md)

| Evaluator output contract | Held mean one-hot squared loss | Held top-one |
|---|---:|---:|
| Frozen original F12 logits | 0.263695677254 | 1,612 / 1,797 |
| Frozen B336 score-only fit, clear rounding to F12 | 0.262340689342 | 1,612 / 1,797 |
| Refitted F12 diagonal head | 0.283102111579 | 1,616 / 1,797 |
| Refitted F12 diagonal head plus one cross | 0.280466509748 | 1,610 / 1,797 |

The clear-rounded B336 output is an accuracy reference. The direct F12 diagonal refit is the native geometric control and need not compute any interaction. Both clear word representations use centers selected on fit only. Both F12 heads recover every word under the exact signed T rule, including the BGV layout where the last live column stores the sum of all ten logits. The candidate's maximum centered absolute word is 6,323 across the three splits. The out-of-interval witness in B336's natural F36 joint head therefore does not carry over. This exact field result supplies no bound for the new high-lift ciphertext phase.

The extra term is the product of two degree-two hidden ciphertexts and has degree four. The direct reference and the shared expression using the two existing squares agree on all 56,200 signed outputs before and after restoring the factor of two. In BGV the prime-field inverse of two preserves the declared word. In CI the half tap requires the corresponding real-scale encoding. Direct multiplication supplies the strong comparable route if that encoding cannot use the original scale. Before the second drop, ordinary degree-two multiplication adds nine limb products per active limb. The single-extra-square route uses six plus reuse and scalar additions. At the frozen B321/B319 profiles this is respectively 27 or 18 BGV limb products and 36 or 24 CI limb products. These are conditional operation counts, without a new timed kernel. [Native column kernel](../../experiments/quantized/two_stage_columns_test.go)

Linear forms followed by squares are established encrypted-inference building blocks, and polarization supplies the cross term. Quadratic functional encryption for digit classification is another example with plaintext functional release. Here the contribution is the held utility and field-admission check for the fixed F12 encrypted continuation. [CryptoNets, Sections 2 and 4.2](https://proceedings.mlr.press/v48/gilad-bachrach16.pdf) · [Dufour-Sans, Gay and Pointcheval](https://eprint.iacr.org/2018/206)

The priced contract returns only ten signed degree-four scores and keeps the original request. It would occupy 22,614,080 B with B321's Q0 reply and 32,436,288 B with B319's Q1 reply, provided the new live phase and projection qualify. It retains the original score tags and the empty key bank in that conditional forecast. The historical B322 transaction additionally returns its separate square. Its recorded latency and traffic belong to that earlier boundary. The utility gate failed before any new transparent or encrypted phase replay. [B322 measured contract](322-classifier-n8192-live-square.md) · [B335 exact realized profiles](335-n8192-ordinary-lwe.md)

The exact replay used the locally pinned UCI Optdigits archive on macOS 27.2.1 arm64, Python 3.12.12, and the cooperative CPU scheduler. Training, validation and field recovery use integer or rational arithmetic. The result closes this one-cross feature family at the frozen criterion and makes no new native performance or security claim.

```sh
python3.12 -B -S -m experiments.stories_b341_hidden_cross_classifier \
  --archive .check/b040/optdigits.zip --verify
```
