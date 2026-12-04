# Independent review · B295 stored T2 collision

The first two rows in the frozen roster have distinct encoded inputs and the same retained T2 word. Their target gap rules out every deterministic suffix that receives only that stored state under the stated absolute accuracy contract. I checked the specification from `c3c12d0d3402e1d045a8b5bb7e75f1a9ea1ec018` and its binding correction `4d9b022aba4ac274f8c4027958eb42873e10129b`. The revised paid-chart amplitude matches the exact values in both the B281 and B282 receipts. [Frozen contract](../batches/295-power-collision-spec.md) · [Exact replay](../../experiments/stories_b295_power_collision.py)

## Independent integer and gap checks

At scale \(2^{24}\) the paid chart encodes the two energies as \(-101945\) and \(-101932\). Both integer rounding distances are strictly less than one half. Adding the realized shift of \(-233017\) gives \(-334962\) and \(-334949\). With \(d=86867969\), each raw square has the following exact decomposition.

| Energy | Raw `2·shifted² − 2^48` | Quotient | Centered remainder |
|---|---:|---:|---:|
| \(-1\) | −281250577627768 | −3237679 | 21376183 |
| \(-8191/8192\) | −281250595045454 | −3237679 | 3958497 |

Both remainders are strictly smaller than \(d/2\) in absolute value, which proves the common centered quotient without depending on the oracle's rounding code. The square and quotient satisfy the selected prefixes' centered bounds. The two rows are already the first pair examined under the declared order. [Exact receipt](../../benchmarks/batch-295-power-collision.json)

The squared targets are \(32\) and \(524288/16391\). Squaring the exact rationals `5.656854` and `5.655647` bounds the first target strictly above the first rational and the second target strictly below the second rational. Thus their gap is greater than `0.001207` and any shared output has absolute error greater than `0.0006035` for at least one input by the triangle inequality. This argument also holds for a complex-valued output or for each slot of a vector of shared outputs. The archived 128-bit enclosures give the tighter displayed gap `0.00120804735415`. The frozen Lean statements specify the same word map and arbitrary complex decoder. [Frozen theorem interfaces](../batches/295-power-collision-theorems.md)

The separate arbitrary-error model places the midpoint of the two ideal T2 observations at distance `2.961780077e-8` from each, within `2^-24`. The common stored phase itself has signed residuals of about `−7.520983878e-8` and `−1.597423724e-8`. It does not witness both error budgets in the midpoint model. That model grants perturbations at the midpoint independently of what the stored arithmetic realizes. Neither result characterizes the sampled errors of a masked computation. Additional inputs such as T1, the raw unrounded power, or an explicitly preserved correction state can separate the two cases.

## Verification

The exact Python replay passed on Python 3.12.12 and macOS arm64. The receipt SHA-256 is `cb3d018ca83d65f71d0479cc4f6d8485fb9b667eea1da618a501c5b550e1f533`. The reviewed keyless Go driver checks all limbs, the zero masks, the common degree-two rescale output and its metadata. This review ran Python and inspected Go source. It supplies no execution claim for that driver, the degree-one relinearization path or a masked circuit.

```sh
python3.12 -B experiments/stories_b295_power_collision.py --verify
```
