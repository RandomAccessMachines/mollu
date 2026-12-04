# B328 · Prealignment fixes the local tensor and leaves the clean fold open only with an extra producer

The four aligned variants recover every high and lowered local tensor slot when the independently produced inputs are granted canonical coefficients and zero masks. They lose both complete fold orders at the fixed `[44,57]` basis. Issuing combined gains on the shared F13 differences lets the canonical model pass the high fold and subsequent drop at both degrees. All six variants fail at the high tensor when the zero-mask producers retain their real signed convolution coefficients. Every preceding producer is exact at that same basis. Close both routes at this fixed arithmetic and price. [Frozen experiment](328-owner-aligned-factor-spec.md) · [Stage receipts](../../benchmarks/batch-328-owner-aligned-factor.json)

## Two interventions on the same energy

With `W=64V` encoded by the owner in its existing gains and offsets, the same contractions supply `W` and `U`. The evaluator forms `W(U−W)=64H` where `H=V(U−64V)`. At the lowered energy output the honest modular scale is changed to `64·Q1⁻¹ mod T`, so the value is decoded with `Q1·64⁻¹ mod T` before the original interval anchor is used. T is an odd prime and 64 is a unit. The exact original F40 words, both release bounds and all fitted-reference gates are retained. This does no encrypted integer division and does no recenter of the derived `U−W` factor. With canonical W and U each having peak at most `(T−1)/2`, the peak of `U−W` is at most `T−1`. B326's original bound on the literal `U−64V` is `65(T−1)/2`. [B326 comparison](326-cross-energy-phase.md) · [BGV scale and switching conventions](https://eprint.iacr.org/2011/277) · [Pinned BGV evaluator](https://github.com/tuneinsight/lattigo/blob/v6.2.0/schemes/bgv/evaluator.go)

The other path issues `g_U−64g_V` and `o_U−64o_V` as gain and offset inputs on the same F13 differences. The evaluator computes the extra contraction. This produces the required factor under the same grant given to the other producers. It retains U for the numerator and V for the left operand of the energy tensor. Its energy tag remains `Q1⁻¹ mod T`. It gives the owner no residual or energy reply to supply. The change adds four panel products at N4096 and two at N8192 before relinearization and head folding. Reusing compatible key types and allowing free operand routing favor this comparison.

| Test with centered producer coefficients | N4096 | N8192 |
| --- | --- | --- |
| Align F4/F13, drop then fold | First failure at shift 64 | First failure at shift 64 |
| Align F5/F12, drop then fold | First failure at shift 64 | First failure at shift 32 |
| Align either profile, fold then drop | First failure at final high shift 1024 | First failure at final high shift 1024 |
| Combine F13 gains, drop then fold | First failure at shift 64 | First failure at shift 64 |
| Combine F13 gains, fold then drop | All steps pass | All steps pass |

Removing the clean producer grant preserves every producer's signed Q1 phase modulo T. At the next product all 4,096 or 8,192 lanes are wrong in each of the corresponding runs. The raw model starts from the actual public encoding of the issued factors and applies both head folds before the energy tensor. It grants zero masks and omits rotation and relinearization noise. The large error therefore exists in the stated literal coefficient lineage. The result neither rules out a physical producer reconditioning step nor estimates actual encrypted failure rates.

## Cost and decision

| Recurrent tight coefficient forecast | N4096 | N8192 |
| --- | ---: | ---: |
| Aligned tag | 1,182,720 B | 1,331,200 B |
| Combined gains | 1,286,144 B | 1,538,048 B |
| Both routes, interval with all gains and offsets supplied free | 975,872 B | 1,124,352 B |
| CKKS under the same compact routing grant | 719,872 B | 997,376 B |

These floors preserve both independent difference precisions required by the original F22 release and the F24 numerator, even when all public routing, gain and offset frames are granted. High feature fold in the centered combined route needs the four feature keys at Q1, giving 718,848 / 1,691,648 B of modeled tight seeded key coefficients. The price excludes a normalized encrypted continuation. B327's attempt to consolidate the differences under the original F22 release misses two rows within its allowed gain brackets. Its alternative physical F24 release changes the output unit. There is no qualified encrypted, runtime or security improvement in B328. [Shared-difference screen](327-shared-f13-difference.md) · [Equivalent CKKS packing grant](324-dual-quantizer-price.md)

The standard-library exact oracle ran on macOS ARM64 with Python 3.12.10 under leases `005fcd67-7635-4a02-9bad-3aefceee8519` and `7ced45cb-e842-4cf7-8a23-2da781e1d34e`. It binds the earlier B326 receipt by SHA-256 and checks exact tags, unchanged finite F40 gates, centered quotient agreements, every physical lane and coefficient-based budgets.

```sh
python3.12 -B -S -m experiments.stories_b328_owner_aligned_factor --verify
```
