# Batch 291 · Smaller high auxiliary prime shifts the precision bottleneck

Close this seed before issuing an evaluation-key bank. The narrower high auxiliary prime admits the exact selected basis under the `2^430` QP screen and raises the minimum modeled working scale above `2^21.47`. Its transparent pipeline still exceeds the `5e-4` terminal gate. Directed comparisons isolate the first sufficient source of failure to the shared Chebyshev powers on this seed. [Frozen search and gate](291-compact-factor-spec.md) · [Exact receipt](../../benchmarks/batch-291-compact-factor.json) · [Independent review](../reviews/batch-291-independent.md)

## Finite prime selection

The high auxiliary prime is the largest unused N16384 splitting prime at most `floor(P0/16)`. It equals `562949952798721`. The original low basis and B284 q0, q1, and CtS-only q14 remain the reference. Fix F24 and the Q1 inverse scale `2^33`, and choose two factor output scales `2^20` and `T*q9/2^20` with their original product scale. The proposal rule generates 1,500 ordered rows, 547 of which fit the width constraint. Six new best-score contenders reach a strict guard replay. The winning row is draw 1,145. The standard-library verifier reconstructs the exact original seed bytes by digest and verifies every selected modulus and guard from the B289 manifest. Its exact total QP is approximately 429.98291 bits. The T4 scale controls the seven-stage minimum, whose logarithm lies in `[21989,21990]/1024`.

The continuous logarithmic study helped set the proposal centers. The exact finite replay supplies the parameter result. The high-P change would require its own key distribution, basis transition and security analysis for an encrypted use. No such material is issued in this batch. [B289 factor manifest](../../benchmarks/batch-289-factor-candidate.json) · [Prime and phase verifier](../../experiments/stories_b291_compact_factor.py)

## Directed phase diagnosis

The frozen precision replay uses B286's exact 64 signed input coefficients. Each factor, product and angle uses integer scalar encoding and centered negacyclic lowering with checked phase headroom. Applying the unchanged F40 polynomial in ideal arithmetic gives a maximum error enclosed around `0.0273909749677` on the twenty points. The largest sine magnitude is bounded by `0.634432781286`, inside `41/64`. The gate failure is already present in the modeled nonlinear input even though it stays inside the polynomial's fit interval. [B286 input and transparent correspondence](286-cosine-rounding.md)

| Counterfactual on the same shifted input | Maximum terminal error, upper summary |
| --- | ---: |
| Ideal powers, factors, product and angles | `0.000408105822` |
| Reconstructed T2/T4/T8, ideal later arithmetic | `0.027014722615` |
| Rounded factors, ideal product and angles | `0.027633644545` |
| Rounded cosine, ideal angles | `0.027368694760` |
| Rounded cosine and angles | `0.027390974968` |

All rows use the ideal F40 evaluator. The reconstruction with ideal powers passes. Keeping the integer T2/T4/T8 with exact factor weights and ideal later evaluation yields a directed failure witness, even with the later rescale error removed. The local power residuals against the corresponding double-angle maps on their reconstructed predecessors are bounded by `1.281e-6`, `1.722e-6`, and `1.519e-6`, respectively. The table's maxima can occur at different points and signed errors can cancel. The power substitution diagnoses the selected seed and gives no universal error floor for the factored representation.

B290 isolated the factor-local rescale loss on the original basis. B291 reduces the pressure on those stages and shows that the shared powers alone can now account for missing the terminal contract. A further factor-only rescale adjustment cannot fix this recorded fixed-power counterfactual. The next discriminating test is a public power schedule comparison on the same inputs, with the exact factors and ideal suffix held fixed, before considering another complete bank. [B290 attribution](290-factor-attribution.md)

## Reproduction

Python 3.12.12 on Darwin ARM64 reproduced the original seed digest and both exact endpoints of the scratch terminal error enclosure. The standard-library command checks exact receipts and rational decisions, with the B286 comparison policy for descriptive binary64 values.

```sh
PYTHONPATH="$PWD" python3.12 -B experiments/stories_b291_compact_factor.py --verify
```
