# Batch 058 independent review

In all four profile and plaintext-prime combinations, the projected gate first
failed at the degree-two square. A fresh encryption of the same clear gate
passed the first complete square and failed at the retry's degree-two fourth
power. Every failing stage disagreed in 8,192 of 8,192 packed slots. This
localizes the observed error before relinearization and before the scheduled
rescale. The fresh control supports the relevance of the incoming phase and
also shows that resetting the gate is insufficient for the tested sequence.
[Frozen protocol](../batches/058-wide-bgv-square-isolation.md) ·
[Raw receipt](../../benchmarks/batch-058-wide-bgv-square-ablation-m1max.json)

## Execution and independent checks

I replayed the receipts with Python exact integers and inspected the pinned
Go source. The encrypted run was produced on Darwin ARM64 with Go 1.25.2,
Lattigo 6.2.0 and `GOMAXPROCS=2`. I reviewed that run without rerunning the
encrypted experiment. Source base `4301e4ac32b750e548fd2fd7e772a639a1c2be53`
and the fixture are shared with Batch 057. Each combination uses one fresh
secret and key bank. The projected and fresh gates use that same secret and
bank with separate encryption randomness. The first 32 held-out rows are fixed.
[Batch 057 review](batch-057-independent.md) ·
[Square runner](../../experiments/quantized/stories_ffn_wide_bgv_square_test.go)

| Evidence | SHA-256 |
|---|---|
| Frozen fixture | `35b657333782cc65b50229b6a8849332b440e157eef5ff1831e65e551a72519f` |
| Local executable | `ef524c84fe6e53006107a1ff23874dce9af05bfeb690bca09a2bebfed65e7951` |
| Source concatenation in the reproduction command | `acabaa641fa717db69bea9f0ba08165e1b9aeb3d396a414fd9a8947b1110d92e` |
| Raw receipt | `2c89d6181725d6e60b9f14a4aa4dce2911f82f78a6c1f55bcee64e5f585caa74` |

I matched the two ordered `Q` arrays and `P` arrays against the four Batch 057
records and independently confirmed primality, roots of order 16,384, and
coprimality. Under the pinned root selection, the batching roots are
`44382371084789094` modulo `166951923053936641` and `161558822706644435`
modulo `166951923054542849`. Raising either root to the power 8,192 gives
`−1` in its field. Both profiles construct the same four-prime internal multiplication
basis, disjoint from `Q`, `P` and `T`. The retained tensor uses it at level 2.
The exact `QP` budgets and key-cap policy are unchanged. The Batch 058 fork
checks at most two successive squares and evaluates the projection directly in memory.
Batch 057 also exercised transport and later stages.
[Shared parameter and projection code](../../experiments/quantized/stories_ffn_wide_bgv_test.go) ·
[Pinned BGV parameters](https://github.com/tuneinsight/lattigo/blob/v6.2.0/schemes/bgv/params.go) ·
[Pinned root selection](https://github.com/tuneinsight/lattigo/blob/v6.2.0/ring/subring.go)

## Phase and arithmetic scope

`MulNew` selects the standard tensor with `ScaleInvariant=false` and the
scale-invariant tensor otherwise. Standard tensoring multiplies the physical
phase product by `T`. The retained arm includes the pinned internal basis
extension and quantization before inspection. Both variants inspect the actual
degree-two ciphertext before calling `RelinearizeNew` on that tensor.
The native decryptor evaluates the degree-two phase by Horner evaluation
under the same secret and copies its metadata. The wrapper copies this phase
into a zero-mask degree-one diagnostic so the shared decoder can check it with
the original scale, level and representation flags. The shared inspector
requires NTT, batched full dimensions, a non-Montgomery phase and a nonzero
mod-`T` scale. The conditional rescale removes exactly one `Q` limb. Only the
successfully scheduled first square in the fresh arm flows into the fourth
power. Inspection reads the tensor and never feeds a decrypted phase back
into the evaluator.
[Square runner](../../experiments/quantized/stories_ffn_wide_bgv_square_test.go) ·
[Pinned tensor and rescale](https://github.com/tuneinsight/lattigo/blob/v6.2.0/schemes/bgv/evaluator.go) ·
[Pinned decryptor](https://github.com/tuneinsight/lattigo/blob/v6.2.0/core/rlwe/decryptor.go)

| Source | Input gate | First raw square | After scheduled first square | Second raw square |
|---|---:|---:|---:|---:|
| Projected | 4/4 exact | 0/4 exact | 0/4 exact | Unexecuted under the stop rule |
| Fresh clear-gate encryption | 4/4 exact | 4/4 exact | 4/4 exact | 0/4 exact |

The 38 stage records match the expected levels, degrees, scales and stop rule.
Each raw tensor has degree two at its input level. Standard records use
`s² mod T` at the tensor, retain it through relinearization, then divide by
the removed prime modulo `T`. The retained records use
`s²/(-Q mod T)`, equal to their initial `s=(-Q mod T)` for these inputs.
The standard raw square uses level 4 and the fresh fourth uses level 3.
The retained profile stays at level 2. The first failing slot is slot zero
throughout. From the fixture, its gate inner product is `−503`, giving
the exact recorded square and fourth-power references `253009` and
`64013554081` for both primes.
[Frozen fixture receipt](../../benchmarks/batch-057-stories-ffn-wide-bgv-fixture.json)

| Profile | Projected gate | Projected raw square | Fresh gate | Fresh raw square | Fresh raw fourth |
|---|---:|---:|---:|---:|---:|
| Standard | 111.07–111.50 | 188.00 | 3.58–3.70 | 69.85–69.98 | 140.56–141.13 |
| Retained scale-invariant | 103.70–103.74 | 172.02–172.06 | 3.58–3.70 | 72.73–72.93 | 142.46–142.85 |

The table uses `log₂` maximum centered physical phase difference, with the
reference encoded at the corresponding level and scale. The raw residual is
computed modulo the active `Q`. The pinned decoder multiplies the phase by
`T` before selecting representatives and reducing to the plaintext field.
A raw residual below `Q/2` can therefore still correspond to a decoding
failure. The retained fresh fourth is an example. These measurements give
neither a lifted integer error law nor a decomposition of the separate
contributions to the retained tensor. The fresh input requires every
client-side gate coordinate, so it remains a diagnostic control.
[Pinned decode path](https://github.com/tuneinsight/lattigo/blob/v6.2.0/schemes/bgv/encoder.go)

## Decision and replay

The first failure point supports closing both frozen configurations. A change
confined to the relinearization key, final rescale or wire format would leave
the measured first boundary unchanged. A follow-up needs a different input
phase or tensor calculation and must first pass both nonlinear boundaries with
the actual encrypted input. The scope is backend-specific and sampled. No
new algebra theorem, qualified deployment, timing result or security estimate
comes from the ablation. The exact modular polynomial and the separate
Batch 057 decoder theorem retain their earlier scope.
[Batch 057 decoder statements](../../Mollu/BGVDecode.lean)

The runner requires a fresh output path and interprets recorded slot errors
as experiment observations. Its source digest is supplied by the invoking
shell. The independent check matched the exact retained files to this digest.
This is a diagnostic publication record. Reproduction uses fresh entropy.

```sh
root="$PWD"
files="$root/experiments/quantized"
digest=$(cat "$files/stories_ffn_wide_bgv_square_test.go" \
  "$files/stories_ffn_wide_bgv_test.go" \
  "$files/stories_ffn_field_jet_test.go" | shasum -a 256 | awk '{print $1}')
(cd "$files" && go test -c -o "$root/.check/b057/quantized-square-review.test")
GOMAXPROCS=2 \
  MOLLU_WIDE_BGV_FIXTURE="$root/.check/b057/wide-bgv-fixture.json" \
  MOLLU_WIDE_SQUARE_SOURCE_SHA256="$digest" \
  MOLLU_WIDE_SQUARE_RECEIPT="$root/.check/b057/square-ablation-review.json" \
  "$root/.check/b057/quantized-square-review.test" -test.run '^TestBatch058WideBGVSquareIsolation$' -test.v
```
