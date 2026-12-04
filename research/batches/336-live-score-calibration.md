# B336 · The live squared contrast misses the held calibration gate

Adding the encrypted `(S₀−S₁)²` feature lowers held squared error by **0.04078%** against the equally tuned score-only readout. Both get **1,612 of 1,797** labels correct, the same count as the original model. The reduction misses the frozen 1% utility gate. The natural joint output words also exceed the existing BGV plaintext chart. Close this readout and retain the original B322 classifier result at its separate-release boundary. [Frozen test](336-live-score-calibration-spec.md) · [Exact receipt](../../benchmarks/batch-336-live-score-calibration.json)

## Held decisions on the pinned classifier

The replay checks the original Optdigits archive and B046's fit, validation and test digests. It fits exact normal equations on the original 3,058 fit rows and selects each strength from the same five-option roster using the 765 validation rows. The full 1,797 supplied test rows remain outside fit and selection. The 12-bit coefficient rounding is included in validation and held evaluation. The score regressions predict one-hot targets without clipping or a probability constraint. [Optdigits, Alpaydin and Kaynak](https://doi.org/10.24432/C50P49) · [B046 data and model](046-learned-two-stage.md)

| Readout | Selected ridge | Held mean one-hot squared loss | Held correct | Scalar scores outside [0,1] |
| --- | ---: | ---: | ---: | ---: |
| Ten scores | 1/4 | 0.262341766449 | 1,612 | 7,160 |
| Ten scores and squared contrast | 4 | 0.262234779077 | 1,612 | 6,970 |

Seven predictions change between the two readouts. The squared feature fixes two classifications and breaks two. Validation alone selects weights. The observed utility concerns the pinned classifier, this fixed contrast and this disjoint readout split. [Paired metrics and ridge roster](../../benchmarks/batch-336-live-score-calibration.json)

## Live integer target and representative constraints

For each output the learned numerator is `Y = b + Σ aᵢSᵢ + c(S₀−S₁)²`. Its denominator is `2²⁴` without the square and `2³⁶` with it. The replay agrees at all 17,970 held words per arm with the two centered live layouts and with the direct alternative. The direct alternative folds the public linear readout into the second head, contracts the model's score difference once through the shared hidden terms, and squares that contrast once for every consumer. The score-only direct control omits the square. Neither comparison assumes separately releasing the source scores. [Exact readout and CSE](../../experiments/stories_b336_score_calibration.py)

The BGV tenth live column contains the sum of the original scores. Its tap is `a₉` and live taps for the first nine columns are `aᵢ−a₉`. The replay restores all public centers. The score tag 118303 and square tag 13568 align exactly modulo `T=147457` by applying the ratio of these tags to the score taps. The centered BGV field decoding still wraps all 17,970 joint numerators on the held records. For example, output zero at rows 337 and 580 has integer words 3,954,033,709 and 11,236,050,197. Both have centered residue −22,453 after the same public center. The difference is `49,384·T`. That scalar residue cannot uniquely recover both words. The score-only readout's `2²⁴` target also wraps on 17,952 words at the same T. A basis extension in Q alone would leave this plaintext ambiguity unchanged. The old root-square lookup relies on receiving a square by itself. [B321 exact release](321-bgv-native-sparse.md) · [Held field witnesses](../../benchmarks/batch-336-live-score-calibration.json)

The existing live scores and square already meet at Q1 for BGV and Q2 for CI. The serialized original scores are each one limb lower. Dropping the square by bare coefficient projection at its old scale changes every one of the 4,096 even coefficients in all four masked BGV draws and all seven CI draws, including the transparent CI control. The BGV projection changes all 4,096 decoded field outputs per masked draw. A real rescale or modulus switch would require the proper ciphertext-level operator and scale. The actual CI scale ratio uses the recorded rounded square tag, which differs from the exact squared score tag by about `−2.545e−39` relatively. Matching the two tags by integer multipliers uses 182 and 126 bits. A nearest-integer score multiplier gives a held ideal slot distortion of at most `1.161e−17` for the joint readout from scalar alignment alone. This leaves quantization of the public center, amplified live noise and mixed coefficient capacity unestablished. The square contribution by itself can wrap even at Q2 after weighting. The available archive lacks all joint live score phases needed to decide cancellation in the combined ciphertext. [B319 recorded tags and phases](319-ci-n8192-native.md) · [Projection and scale receipt](../../benchmarks/batch-336-live-score-calibration.json)

## Storage cost of the proposed boundary

| Reply bytes, same header and coefficient model | B321 BGV | B319 CI-CKKS |
| --- | ---: | ---: |
| Historical ten raw scores and separate square | 3,509,312 | 5,265,472 |
| Keyless ten degree-eight readouts at the live common prefix | 9,492,512 | 12,718,112 |
| Shared square reduced to degree four before mixing, wire geometry | 5,273,632 | 7,065,632 |
| Score-only degree-four readout at the original score prefix, wire geometry | 2,560,032 | 3,993,632 |

These rows label distinct output contracts and forecast the corresponding frames. The no-key joint path zero-pads degree-four score terms into degree-eight sums. Direct CSE retains one degree-eight square for all classes. A hypothetical independent no-P radix-16 switch of powers `s⁵` through `s⁸` on that one square needs four new key families, approximately 3.67 MB or 7.08 MB of seeded coefficient payload in the two live bases. This is a cost model for an unqualified alternative. Adding a 53-bit limb to both request and joint reply would add 11,831,296 tight bytes and change the exposure. The retained-prefix and frame arithmetic does not establish that the encrypted mixed words fit or meet any new precision contract. The frozen utility and BGV signed-range gates reject the readout before an output-tag search or native run. [Old measured boundary](322-classifier-n8192-live-square.md) · [Frame and key accounting](../../benchmarks/batch-336-live-score-calibration.json)

## Reproduction

The exact replay passed on macOS ARM64 with Python 3.12.10 under CPU lease `8fa0d938-4d68-4421-906a-b2725cbf28bb`. The audit reads the realized finite CI tags separately from the ideal scale relation. It binds the compressed native captures by their uncompressed SHA-256 hashes, and checks the training archive against the B046 pin. No new encrypted executions or timings were collected.

```sh
python3.12 -B -S -m experiments.stories_b336_score_calibration \
  --archive .check/b040/optdigits.zip --verify
```
