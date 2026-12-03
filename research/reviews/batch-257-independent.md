# Independent review of Batch 257

The public pre-encoding produces an honest post-drop modular scale of one under the pinned BGV operations. It still fails on the granted clean centered representative at all three priced endpoints. The independent reconstruction reproduced 63 centered coefficient wraps and 32 wrong query energies in every field for both the original and unit output scales. Both signed CRT modes miss the `5e-4` energy contract on all 32 queries despite every decoded energy staying in the chart. This closes the frozen repair of the B250 early-low path. [Frozen protocol](../batches/257-unit-drop-scale-spec.md) · [Native comparator and B250 scope](../batches/250-split-rms-energy.md) · [Exact receipt](../../benchmarks/batch-257-unit-drop-scale.json)

## Backend and mathematical scope

In Lattigo 6.2.0, `EncodeRingT` multiplies the encoded coefficients by the supplied modular scale. The ordinary tensor multiplies operand scales and applies the plaintext modulus to its coefficient products. With pre-encoded gain at `d mod t`, difference at one and the merged mean/skip at `d mod t`, the mean and product share the exact same scale. The ordinary rescale divides the modular scale by d, so the stock operation produces scale one because all tested d are units modulo t. A native follow-up would have to preserve the degree-two output through rescale so all three components and their remainders are processed. From normalized inputs `G_s + t·e_g` and `D + t·e_d`, the product still has the term `t²·e_g·e_d`. The chosen scale changes the centered gain lift `G_s` and can change error contributions involving it. [Pinned BGV encoder](https://github.com/tuneinsight/lattigo/blob/v6.2.0/schemes/bgv/encoder.go#L203) · [Pinned ordinary tensor](https://github.com/tuneinsight/lattigo/blob/v6.2.0/schemes/bgv/evaluator.go#L592) · [Pinned rescale](https://github.com/tuneinsight/lattigo/blob/v6.2.0/schemes/bgv/evaluator.go#L1363)

`Mollu.KeylessColumns.normalized_lower_phase` assumes the realized component quotient relations and accounts for the full remainder phase. It supplies no premise that the resultant low-quadratic or relinearized phase is the centered representative granted in B257. The screened representative, fixed F10/F12 quantizer and actual priced `[q₀,d]` define the rejection. Different representatives, auxiliary bases, schedules and realized error laws remain separate cases. The 17-bit auxiliary modulus is a pricing assumption and the experiment supplies a deterministic numerical result. It contributes no native performance, concrete security estimate or new cryptographic construction. [Existing lowering theorem](../../Mollu/KeylessColumns.lean)

## Independently rebuilt wrap witness

I reconstructed the public quantizer with signed integer nearest-even division and verified the ideal residual and energy gates. Starting from both full physical BGV rows, each subring root has exactly four agreeing occurrences. The inverse uses increasing-span butterflies and a distinct primitive root in the degree-4,096 subring. A single wide-integer square with signed balanced digits supplies the exact linear convolution, then subtracting coefficients one degree apart gives the negacyclic product. For a monomial of degree with 2-adic valuation `r < 6`, the public shift `5^(32·2^(5−r))` reverses its sign. The 64-term feature sum therefore vanishes on those monomials. Degrees divisible by 64 are fixed and multiplied by 64. The independent script validates all 32 unwrapped energies and all centered readouts. [Independent executable](../../experiments/review_b257_unit_drop_scale.py)

For `E` the resulting energy polynomial, define each carry as `(E_j − center_q₀(E_j))/q₀`. At the first query root `z`, the independently computed carry polynomial has the following residues. The changed result equals the ideal result minus `q₀` times that carry evaluation modulo t. The token pair in all three rows is `(259,421)`.

| Field t | Ideal first residue | Centered first residue | Carry polynomial at z mod t |
|---|---:|---:|---:|
| 193,238,228,697,089 | 182,665,152,772,253 | 154,742,425,535,254 | 115,040,098,005,237 |
| 14,123,009 | 1,778,942 | 11,860,464 | 1,819,724 |
| 14,155,777 | 1,318,457 | 6,241,581 | 46,257 |

The ideal signed energies fit the single and two-field CRT capacities. I separately recombined both sets of observed residues and matched every archived CRT error maximum and failed-query count. The unchanged B250 `d^-1` control also reproduced its archived first-witness residues and peak coefficients in each field. The resulting decision concerns the original priced bases and centered subcase. A different basis or phase representation needs a new discriminating test.

## Reproduction

I reviewed writer commit `aa57bfc` against freeze `3f9a9662393002e8120ccda9cc28ce9e101d4c3b`. The exact receipt SHA-256 is `58aefe2f8307f41eca894bb1d44865e7e3918c0e7e118c0ca0a6e2a6cbe9c8fd` and the writer source SHA-256 is `26cec119bf3cb4fd0a186d4df0fa478ca591fb295f10144c9c9e225d4760cb12`. Both exact Python replays passed on macOS ARM64. The review used the pinned Go module as source evidence.

```sh
python3.12 -B -m experiments.stories_b257_unit_drop_scale --verify
python3.12 -B -m experiments.review_b257_unit_drop_scale
```
