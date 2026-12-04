# Independent review · Batch 291

The selected high-basis seed fails the frozen public precision gate. Replacing only the ideal Chebyshev powers with their reconstructed integer counterparts is sufficient to reproduce a failure. An ideal evaluation from the same shifted input passes at the twenty frozen points. I checked source `3565fd4acb3fe0b1e9d46b14409d0909de47a1a1` against the contract archived at `edd9d0404cb5ee703e07e819dc7f507c68809414`. [Frozen specification](../batches/291-compact-factor-spec.md) · [Exact replay](../../experiments/stories_b291_compact_factor.py)

I factored each selected modulus minus one and checked Lucas primality witnesses `[3, 5, 3, 3, 19, 5, 3, 3, 10, 5, 7, 20, 3, 3, 6, 7]` in the recorded Q-then-P order. The sixteen primes are distinct and each is one modulo 32768. Fermat witnesses exclude all fifteen larger splitting candidates under the proposed high auxiliary ceiling. The selected auxiliary prime is `562949952798721`. The unchanged B284 CtS-only prime `35184372121601` meets the declared public gain floor with ratio `562949953945616/562949952798721`. The Q0/Q1 endpoints match B281. The exact product has log₂ strictly between `440302/1024` and `440303/1024`, below the 430-bit screen. These checks establish the finite geometry. They leave native basis-transition behavior and joint key security open. The auxiliary prime coincides with the historical B281 high top prime and is distinct from every Q prime in the current B291 high basis. The low producer stays outside this basis change. The replay uses no issued high key or material derived from prior keys. [Prime manifest and finite search](../../benchmarks/batch-291-compact-factor.json) · [B281 geometry](../batches/281-wide-energy.md)

## Precision comparison

Using the archived signed input words, I rebuilt the rounded powers with separate positive and wraparound sums for the negacyclic coefficients. I evaluated their embeddings with an 82-digit trigonometric expansion. For the ideal control I used the unsplit degree-seven factors on \(T_2(x)\). For the stored-power control I separately evaluated the four branch terms from \(T_6=2T_4T_2-T_2\) and \(T_{8+j}=2T_8T_j-T_{8-j}\). Both controls feed three exact double angles and the ideal F40 polynomial. Their maximum errors against \(8/\sqrt{9+7e}\) agree with the directed archive.

| Public execution | Maximum error | Witness slot |
|---|---:|---:|
| All ideal from the same decoded shifted input | `0.00040810582185` | 16 |
| Reconstructed T2/T4/T8, ideal later operations | `0.02701472261431` | 8 |
| Complete centered scalar and angle path, with ideal F40 | `0.02739097496768` | 8 |

At slot 8 the fully reconstructed sine is about `−0.63290714647`, inside `±41/64`. The ideal F40 output is `5.62946327452` against `5.65685424949`. The success of the all-ideal control uses the same shifted input, including its initial quantization. The fixed-power comparison establishes sufficiency of the combined stored-power perturbations. Their individual effects, cancellation with later errors, and an alternative power schedule each require separate evidence. The result closes this public seed under the predeclared ideal-suffix screen. Fresh encrypted precision, realizable inverse arithmetic, timings and a cryptographic-security comparison are still untested. [Scope and decision](../batches/291-compact-factor.md)

The standard-library replay passed on Python 3.12.12 under macOS arm64. Receipt SHA-256 is `cd47ba8e67eca7969b9c1df2d26517e6fef802043a3c357c2dfc9fb186edaff1`.

```sh
PYTHONPATH="$PWD" python3.12 -B experiments/stories_b291_compact_factor.py --verify
```
