# Batch 275 · The B271 readouts leave room for an ideal normalized join

Both observed layouts in both B271 draws satisfy the B268
output gates when the actual readouts feed an ideal inverse and
join. The largest fitted complex error is at most `4.88933e-5`.
It stays below `9.52390e-5` when every ideal real inverse can
receive an additional arbitrary perturbation of `1.2e-4` in
absolute value. The independent rounding allowance covers the
real scalar B272 result if its carry and phase inputs qualify.
It leaves the actual native lift and join to be tested.
[Frozen reference](275-rms-reference-join-spec.md) ·
[Outward error intervals](../../benchmarks/batch-275-rms-reference-join.json)

| B271 block and layout | Ideal fitted complex | Perturbed fitted complex | Ideal model component | Perturbed model component |
| --- | ---: | ---: | ---: | ---: |
| 0 · B | `4.15743e-5` | `8.67413e-5` | `6.21994e-4` | `6.41718e-4` |
| 0 · C | `4.32894e-5` | `9.43528e-5` | `5.99278e-4` | `6.19002e-4` |
| 1 · B | `4.42729e-5` | `8.77398e-5` | `5.95901e-4` | `6.15625e-4` |
| 1 · C | `4.88933e-5` | `9.52390e-5` | `6.13869e-4` | `6.33593e-4` |

The checker uses the exact B219 prepared words, the B170
trained gamma and polynomial, the signed observed coefficient
arrays and the binary64 residuals at every physical lane. All
16,384 slot comparisons retain the original mapping. The exact
integer square root of the scaled squared inverse gives directed
160-bit intervals. Linear multiplication by each observed
residual and its gamma preserves the bounds after ordering the
signed endpoints. In C the two coordinates use their individual
query inverses. Independent component extremes conservatively
bound the complex norm without assuming independence or fitting
any parameter to the archived draws. The receipt gives lower
and upper endpoints in units of `1e-12`.

The tightest fitted headroom for an additional additive complex
output error is greater than `4.04e-4` on these readouts after
the real inverse allowance. The run uses trusted existing states
and contains no Go execution or encrypted error model. It gives
neither a lower bound on refresh cost nor a guarantee that
fresh draws qualify. Use it to distinguish a tractable final
precision budget from a physically incorrect sparse lift.
[B271 native intake](271-paid-scale-rms.md) · [B272 scalar enclosure](272-fused-inverse.md)

```sh
python3.12 -B -m experiments.replay_b275_rms_reference --verify
```

The reference and replay ran on Darwin ARM64 with Python
3.12.12 using the identical two archived B271 key blocks.
[Independent all-slot Decimal check](../reviews/batch-275-independent.md)
