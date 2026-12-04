# B326 factored cross energy exceeds the priced BGV phase budget

Both low-precision residuals passed the complete 32-row clear accuracy test with an F24 numerator and a separately released F22 residual. At the priced [44,57]-bit Q basis, the literal product failed exact phase recovery in all four cases. The first high-level failure is a single wrapped coefficient at index zero in the cross-product tensor. It changes every physical slot before any fold. Holding the drop prime fixed, a larger retained prime restores exact decoding in selected schedules. The remaining payload margins against the existing CKKS layouts are small, and the common optimistic packing model already favors CKKS. [Frozen protocol](326-cross-energy-phase-spec.md) · [Exact receipt](../../benchmarks/batch-326-cross-energy-phase.json)

## Finite accuracy and coding

For integer numerator U at F24 and coarse V at F17, V(U−64V) is in F40 and represents (v(2u-v)=u^2-(u-v)^2). The F41 spelling is always twice this integer. The implementation forms the F40 product directly. No additional division is priced or assumed. The exact original input contract supplies the quantized gain, difference and offset factors. The replay constructs the three residuals with the B266 signed panel folds and checks all root slots. The low V roster shares one difference family with either the F22 release or the F24 numerator. F22 is a separate release and remains a spectator in the energy product.

| V gain/difference | Inclusive F40 span | Difference gcd | Max chart error | Max fitted error | Max model error |
|---|---:|---:|---:|---:|---:|
| F5/F12 | 8,898,840,031,691 | 1 | 0.000184637325 | 0.000267211477 | 0.000621799904 |
| F4/F13 | 8,899,605,399,533 | 1 | 0.000499594316 | 0.000389316081 | 0.000676800024 |

The chart maximum covers both transport targets. Fitted and model maxima are rounded outward after bounding the ideal square-root inverse and distributing the full ±3/25000 perturbation through each feature. The gates are 0.0005 for the chart and fitted target and 0.002 for the normalized model target. The receipt contains the F22 release checks separately. The all-32 observed interval, used as a coding anchor in this finite check, extends beyond the calibration extrema for both V choices. The result establishes neither a calibration-only interval for new inputs nor a ciphertext implementation of the inverse. [B266 integer transport](266-bgv-row-pair-spec.md) · [B323 fitted/model definitions](../../experiments/replay_b323_rms_scalar.py)

## Exact late-drop comparison

Let (W=U-64V) in the integer negacyclic ring with granted canonical centered U and V lifts. The literal evaluation keeps W as produced by linear arithmetic. The transparent product uses this exact W. The stock t-scaled drop divides (x-T\rho) by (q_1), where (\rho=\operatorname{center}(xT^{-1}\bmod q_1)). The low decoder multiplies by (q_1\bmod T). Signed Galois folds consume the entire previous phase. At N8192 the earlier panel fold places the product in the even subring, so the six feature folds keep coefficient indices divisible by 128. At N4096 they keep multiples of 64. Each retained coefficient receives a factor of 64. The independent lane permutation verifies every fold along with a direct coefficient projection and the B266 quotient cross-check. [Drop oracle](../../experiments/stories_b258_late_bgv_square.py) · [High-fold predecessor](../../experiments/stories_b259_high_fold_drop.py) · [B326 replay](../../experiments/stories_b326_cross_energy_phase.py)

At the priced basis the initial N8192 low tensor happens to decode correctly after the drop despite the high mismatch. It loses exactness during the first low fold. At N4096 the dropped tensor already differs. High folding the literal product also fails the complete check. The reported wrap witnesses use exact integers. Coprimality and invertible plaintext evaluation imply that if any coefficient changes by a nonzero modulus multiple modulo T, at least one slot must differ. Here the only initial wrapped coefficient is the constant and all slots differ.

An optimistic diagnostic centers (W) modulo T before multiplying. High-fold-then-drop then recovers every word at both sizes and for both V choices. The low fold still fails. The two W lifts differ by (T\kappa) with (|\kappa_i|\leq32). The replay checks that the literal tensor retains (T V\kappa). Treating the centered leaf as a new phase would require a real carry correction or a representation that supplies it. Merely centering the plaintext polynomial in the analysis leaves that carry in the RLWE error. Even the literal clean model grants centered upstream U and V and zero masks. These observations neither prove that a particular noisy draw fails nor establish the accuracy and security of a repaired encrypted path.

| N | First Q widths tested that pass literal phase | Qualifying fold order | Modeled recurring bytes | Original CKKS layout | Common optimistic CKKS |
|---:|---|---|---:|---:|---:|
| 4096 | [51,57] | Both | 1,158,144 | 1,162,240 | 719,872 |
| 8192 | [50,57] | Low fold | 1,417,216 | 1,439,744 | 997,376 |

This search fixes (q_1), the plaintext field and auxiliary prime, and tests one largest compatible prime per increased Q0 width under the original CKKS layout's recurrent byte cap. It does not exclude a different (q_1), packing or backend. The byte price includes the unchanged original-factor ingress and the two released states. A four-key implementation of the six folds takes eight rotations. Moving those four keys from Q0 to Q1 at the priced basis raises the modeled seeded key coefficient payload from 362,496 to 718,848 bytes at N4096 and 974,848 to 1,691,648 bytes at N8192. These are coefficient models. There are no native timings or matched-security conclusions. The eventual normalization or encrypted consumer conversion would add further cost.

## Decision

Close the literal [44,57] pitch. Keep the exact low-resolution cross statistic and the observed carry that prevents its optimistic phase from being free. Wider Q0 passes only a clean pre-normalization screen with small margins against the original CKKS layout and a loss under common optimistic packing. Advance a narrower representation only when it can construct its small multiplicand from the original factors without a hidden carry reissue and prices the complete conversion and next nonlinear consumer. The earlier high-fold predecessor already supplies the fold-order idea. No algorithmic novelty or measured CKKS advantage is established.

Reproduction on macOS 27.2.1 arm64 with Python 3.12.12 used a cooperative one-core local experiment lease. No random draws or external numerical libraries are used.

```sh
python3.12 -B -S -m experiments.stories_b326_cross_energy_phase --verify
```
