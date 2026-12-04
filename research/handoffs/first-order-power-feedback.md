# First-order correction on the public B291 trace

The public B291 seed has a sufficient error in its stored
Chebyshev powers. Applying exact first-order correction
using the stored power residuals recovers the original
terminal gate with the same shifted input and ideal
factors, double angles, and F40 polynomial. The pilot
grants exact residual phase arithmetic.
[Frozen pilot](../batches/293-error-feedback-spec.md) ·
[Exact directed receipt](../../benchmarks/batch-293-error-feedback-pilot.json)

| Power input to the ideal suffix | Maximum complex error |
| --- | ---: |
| Stored integer powers | 0.0270147226143 |
| Ideal powers from the same shifted input | 0.0004081058219 |
| First-order corrected stored powers | 0.0004081055981 |

The last two rows meet 5e-4. The greatest upper summary
for a corrected power's discrepancy from the ideal
power is 6.09e-11. These results use the same twenty
positions and no newly encrypted data.

For a stored power p, ideal predecessor t and local
residual η, write p=t+δ. The next actual power introduces
`4pδ−2δ²+η` relative to the next ideal one. The pilot
updates E by `4pE+η`. Subtracting E leaves a quadratic
remainder plus the propagated difference between E and δ.
This explains the modeled gain without positing a new
uniform bound or independent noise.

There is a compact candidate for the propagation
multiplication once the residual phase is available.
Treat the real and imaginary components of `p+iE` as
the power and correction. One square propagates the
linear term into the imaginary component and perturbs
the real component by a quadratic term in E. This uses
the known complex packing identity. The prospective
contribution is applying it to encrypted centered rescale
error with the correct phase and scale. Extraction,
reinjection and conversion costs require tests. B292's
complete scalar lift count still constrains exact
phase-only reconstruction.
[Existing complex packing and closest comparison](../literature.md#batches-262266--compact-prepared-residual-and-energy) ·
[B292 exact lift count](../batches/292-repeated-drop.md)

The next acceptance gate is a bounded nonzero-mask
primitive for computing or carrying the residual phase at
the scale used by the next power. It needs an exact phase
map, explicit wrap behavior and charged key material and
rescaling. Keep stock and separately computed higher
precision powers as the comparison. Until that step,
the pilot supplies no encrypted correctness, security,
runtime or memory claim.

```sh
PYTHONPATH="$PWD" python3.12 -B experiments/stories_b293_error_feedback.py --verify
```
