# Batch 272 · A fused inverse RMS on the stock sine

Advance the degree-15 fused scalar to the native coefficient-to-slot gate. In the frozen real model it has a uniform absolute error of at most `1.16724e-4` across all 33 carry sectors and the complete chart `e∈[-1,1]`. Degree 11 fails on a reachable modeled input. The fused composition consumes four modeled polynomial levels after the common sine. The tested seven-level stock cascade misses the accuracy gate on this wider chart. An accuracy-eligible, separately tuned cascade remains necessary for a native comparison. [Frozen specification](272-fused-inverse-spec.md) · [Arithmetic receipt](../../benchmarks/batch-272-fused-inverse.json)

## Scalar result

For `a=7·2^102/(q0·q1)` and normalized phase `I+a·e`, let `s` denote the output of the actual B268 cosine array and its three `2v²−1` stages. The B268 profile was built with an active arcsine, which leaves `Sqrt2Pi=1` and a sine of amplitude one. The experiment keeps that exact prefix and replaces its final stage with a monomial polynomial fitted to

```
h(s) = 8 / sqrt(9 + 7·asin(s)/(2πa)).
```

At the ideal `s=sin(2πa·e)`, this equals `8/sqrt(9+7e)`, since `2πa<π/2`. The fitted interval `[-41/64,41/64]` contains the full stock sine output, whose magnitude is bounded by `0.634407783`. Coefficients are exact multiples of `2^-40`. The receipt retains their integers. The selected fit's coefficient magnitudes are at most `641.365` and its absolute monomial sum on the fitting interval is at most `19.266`. Its integers fit within 53 bits, so a binary64 loader can represent the declared dyadics exactly before native encoding. [Pinned B268 export](../../benchmarks/batch-268-stock-refresh-screen-raw.json) · [Stock EvalMod](https://github.com/tuneinsight/lattigo/blob/v6.2.0/circuits/ckks/mod1/mod1_evaluator.go#L89-L139)

| Degree | Modeled depth | Uniform ideal composite error upper bound | Largest stock-input grid error | Largest absolute coefficient |
| ---: | ---: | ---: | ---: | ---: |
| 5 | 3 | `0.088842` | `0.058827` | `6.790` |
| 7 | 3 | `0.022450` | `0.017184` | `15.920` |
| 11 | 4 | `0.00152257` | `0.00132063` | `96.828` |
| **15** | **4** | **`0.000116724`** | `0.000098083` | `641.365` |
| 23 | 5 | `0.00001100` | `0.0000005271` | `53,955.138` |
| 31 | 5 | `0.00001044` | `0.00000000287` | `4,694,238.15` |

The separate control takes the same sine into the actual archived degree-seven arcsine, divides by `a·QDiff`, and applies the actual B170 degree-15 Chebyshev RMS fit. Its observed error on the 67,617 modeled stock-input nodes is `0.01043004`. Supplying the ideal principal arcsine to the same B170 fit yields a grid error of `1.87732e-5`. Degree 11's witnessed stock-input error is at least `0.0013206326960` at `(I,e)=(-16,-249/256)`. The rejections concern the tested fits. [B170 coefficient fixture](../../benchmarks/batch-170-residual-rms-fixture.json)

## Enclosure and remaining error

The checker applies directed 160-bit dyadic intervals to the archived stock coefficients, a cosine Taylor enclosure, the arcsine series with a geometric tail, and an integer square-root bracket. It covers gaps using linear interpolation and `step²·sup|f''|/8`. The second-derivative bound for the fused polynomial includes the change from the exact basis conversion to the quantized monomial coefficients. Each double-angle step carries a cosine error `ε` to at most `4ε+2ε²`, because the ideal cosine is bounded by one. The resulting sine error is at most `2.293e-7`. The guard-interval bound `|h′|≤20.458` then propagates that error through the inverse target.

With all other error absent, the selected fit leaves room for approximately `1.8735e-5` additional real error at the sine output. This margin follows from the stated absolute inverse gate, the uniform fit and the guard. The paid B271 ingress gives `a′=a·(1−1/q2)²`. The same enclosure applies to the effective chart `e′=(1−1/q2)² e` in `[-1,1]`. Its exact normalization change costs at most `20/q2` in the inverse, since `|g′(e)|<10` there. Measured B271 input errors, lift and switching residuals, complex leakage, and ciphertext polynomial evaluation rounding require separate checks. [Paid coefficient ingress](271-paid-scale-rms.md)

## Scheduling decision

The candidate can install the selected monomial array as the polynomial in the stock final stage, while retaining the exact cosine and double-angle `Parameters`. The new path must preserve the actual scale at that output before checking the coefficient-to-slot ordering, inverse and residual join. Rebuilding a no-inverse stock profile changes the common sine. The actual polynomial schedule needs a level check because the stock nominal-64 literal reserves one additional level over the executed degree-63 polynomial.

Both coefficient-first paths can omit the high StC already. Both pay the new low diagonal map and a normalized raised trace. For the 32-coefficient shape with `LogSlots=4` at `N=16384`, stock Trace visits nine powers-of-two rotations, `2^4` through `2^12`. Sparse CtS repacks the imaginary half with rotation `2^4`. Sharing that key requires compatible basis and lineage at the highest needed level. The final consumers must charge the slot expansion or lane conversion, residual join and any ring switches they actually use. There is no native bank, key traffic, or latency observation in B272. [Coefficient-layout design](269-periodic-rms.md) · [Stock Trace](https://github.com/tuneinsight/lattigo/blob/v6.2.0/core/rlwe/inner_sum.go#L36-L113) · [Sparse CtS](https://github.com/tuneinsight/lattigo/blob/v6.2.0/circuits/ckks/dft/dft.go#L235-L286)

Functional CKKS already provides coefficient input and periodic nonlinear evaluation. The contribution here is a selected RMS polynomial on the exact existing sine and chart, with an enclosure and explicit depth and conditioning costs. The next gate checks actual raised-phase and sparse CtS output from the paid B271 ingress before evaluating this polynomial and joining the retained encrypted residual. [Alexandru, Kim and Polyakov, §3.1](https://opencryptology.org/2024/1623/versions/20260428T172000Z.pdf#page=15)

## Reproduction

```sh
python3.12 -B tools/research_resources.py run --owner mollu-b272-scalar --kind verification \
  --cpu 1 --ram-mib 512 --wait-seconds 30 -- \
  python3.12 -B -m experiments.stories_b272_fused_inverse --verify
```

Python 3.12.12 on Darwin ARM64 produced the receipt under a one-CPU cooperative lease. Replay uses the frozen dyadic fit coefficients and checks the source and input hashes, exact bounds, sampled controls and selected degree. The run executes no Go ciphertext operations, model inference, Lean or parameter estimators. [Independent mathematical review](../reviews/batch-272-independent.md)
