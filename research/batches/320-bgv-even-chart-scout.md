# B320 · The even BGV chart needs a new ingress, while its frames stay full size

The strongest next BGV baseline candidate uses true degree-4096 `Y=X²` encoding and matching trusted projection inside the B316 N8192 profile. It cuts the transform lengths used for message conversion and leaves encrypted tensor work and frame geometry unchanged. A decoder-only projection cannot recover any of the three archived masked B315 squares. Preserve the already qualified B316 basis for the next sparse correctness check. [Frozen scope](320-bgv-even-chart-spec.md) · [Exact receipt](../../benchmarks/batch-320-bgv-even-chart-scout.json)

## Distinct root layouts

The two native rows use exponents `5^j` and `−5^j` at the primitive order-16384 root, with `0 ≤ j < 4096`. B316 loads `[u₀,…,u₄₀₉₅]` into each row, making the clear field message invariant under inversion. For `Y=X²` the fibers have exponents `e` and `e+8192`. Since `5^2048 = 8193 mod 16384`, these fibers pair columns `j` and `j+2048` inside each row. Given halves `u_A` and `u_B` of the 4,096 queries in the smaller native row order, the new large rows are `[u_A,u_A]` and `[u_B,u_B]`. The small model recovers `[0,…,7]` from true sparse ingress and `[2,3,4,5,2,3,4,5]` after applying the small decoder to the old copied-row ingress. Even the archived transparent B315 contrast has all 4,096 odd coefficients nonzero in the field. [Pinned row permutation](https://github.com/tuneinsight/lattigo/blob/v6.2.0/schemes/bgv/encoder.go#L110-L132) · [Existing width-aware converter](../../experiments/quantized/two_stage_column_codec_test.go#L86-L153)

The proposed binding uses a degree-4096 message encoder with standard batch dimensions `Rows=1, Cols=11`. Its sparse transform embeds even coefficients into the full ambient ring. Keep the ambient N8192 secret and samplers, and decrypt the full-degree ciphertext before the existing root-fiber averaging. For a phase `U(X)=A(Y)+X B(Y)`, averaging its two Q-domain root values divides their sum by two modulo each odd prime and gives exactly `A`. It keeps **every even phase coefficient**, including errors. The phase of a performed square projects to `A²+Y B²`. Projecting the ciphertext components separately would not in general give the projected phase because products of odd mask and secret components also contribute to it. The exact small model checks the averaging rule on mixed-parity words and takes a pure odd `10X` whose square has even word `100`, centered to `−93` modulo `193` and changed modulo the plaintext prime `97`. [Pinned sparse NTT](https://github.com/tuneinsight/lattigo/blob/v6.2.0/core/rlwe/utils.go#L187-L231) · [Repository parity phase algebra](../../Mollu/Parity.lean#L8-L29)

## Replayed obstruction at the old basis

Write the captured B315 square as `U² = V + Q_active K` over signed negacyclic coefficients, with `V` the native centered T-normalized result. Projection keeps `K[::2]`. As Q_active is invertible modulo T, an even coefficient with `K ≠ 0 mod T` survives as a field error. Decode the projected actual `V` and projected unwrapped `U²` in the same small field chart and compare. This checks the effect of projection on the **archived** phases. Neither side of that comparison is an encrypted output of the proposed sparse ingress. [Replay source](../../experiments/stories_b320_bgv_even_chart.py)

| Archived B315 draw | Even off-coset | Odd off-coset | Wrong projected field positions |
| --- | ---: | ---: | ---: |
| Transparent mixed | 0 | 0 | 0 / 4,096 |
| Masked synthetic | 1,092 | 1,114 | 4,096 / 4,096 |
| Masked mixed 0 | 979 | 966 | 4,096 / 4,096 |
| Masked mixed 1 | 52 | 50 | 4,096 / 4,096 |

All four B316 archived squares have zero off-coset coefficients of either parity. Re-encoding in the actual even subring changes the plaintext and the ensuing masked phase. This parity result rules out a free decoder fix on the captured narrower-basis outputs. It supplies no failure prediction for a fresh sparse run at that narrower basis. [B315 archive](315-bgv-ring-lift.md) · [B316 archive](316-bgv-sized-keep.md)

## Costs and next gate

| Component | B316 dense geometry | True even candidate at the same basis |
| --- | ---: | ---: |
| 64-ciphertext request bytes | 20,054,048 observed | 20,054,048 modeled |
| Ten original-score reply bytes | 2,560,032 observed | 2,560,032 modeled |
| Live-square reply bytes | 949,280 observed | 949,280 modeled |
| Total bytes | 23,563,360 observed | 23,563,360 modeled |
| Component pointwise limb products by tensor | 288 / 180 / 30 modeled | 288 / 180 / 30 modeled |
| Evaluation-key bytes | 0 | 0 |

The client conversion model has 64 inverse T and 256 forward Q transforms on input, plus 12 inverse Q and 11 forward T transforms for the released scores and square. These transform lengths change from 8,192 to 4,096. Sparse input additionally writes 2,097,152 replicated NTT words to the full arrays. Sparse release averages 49,152 pairs before the smaller decode. Secret generation, encryption, decryption and server operations still use full-degree masks and arrays. Frame headers bind the distinct dimensions even though frame lengths coincide. Costs for constructor setup, projection plans, copies, allocations and actual latency remain unmeasured. [Tight frame constructor](../../experiments/quantized/two_stage_transport_test.go#L46-L95) · [Client release transform](https://github.com/tuneinsight/lattigo/blob/v6.2.0/schemes/bgv/encoder.go#L469-L489)

Qualify the true even chart once at the exact B316 basis. Reuse the width-aware projection because the B242 sparse wrapper fixes its message degree at 512. Include a transparent end-to-end reference and fresh independent masked draws on the existing cohorts, with both full-frame metadata and exact logical score, field, and recovered-square gates. Audit phase parity before the projector and reject any silent loss of logical queries. If qualified, compare the client conversion span against B316 dense release configured to return only the required 4,096 independent values per request. Keep the full redundant-row check outside the online span. No native build, timing, or security re-estimation ran in B320. [B242 sparse binding](../../experiments/quantized/two_stage_b242_fresh_client_test.go#L44-L86)

```sh
python3.12 -B -S -m experiments.stories_b320_bgv_even_chart --verify
```
