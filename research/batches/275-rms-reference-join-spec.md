# Batch 275 · Exact reference join on the B271 readouts

Frozen 2026-12-04 before evaluating the reference join. Use the
two B271 key blocks with B and C from native receipt SHA-256
`1116c4badace5156ad4f0404739a9ec7b368f389cda5c0fe127f0609bc794d40`.
Read the actual binary64 residuals and the centered signed
Q0 coefficients at spacing 256 with their exact scale tags.
Keep the actual 32-real and two-16-lane layouts, the B170 trained
gamma and model output and the B268 reference and accuracy
contracts. Compare all 4,096 complex slots per arm. The fitted
target uses the exact F46 prepared residual and B170 degree-15
Chebyshev polynomial over its prepared chart. The model target
uses B170's original normalized outputs. Require complex maximum
error at most `5e-4` against the fitted target and component
maximum error at most `2e-3` against the model.

Evaluate `8/sqrt(9+7e)` with exact rational square-root
enclosures for each realized chart coefficient `e`. For B apply
the corresponding real scalar to its entire complex residual.
For C each real lane receives its own inverse from the mapped
query. Multiply by the corresponding public gamma. Price one
additional real inverse perturbation of absolute magnitude at
most `3/25000` per lane, enough to cover B272's candidate bound
if its exact scalar hypotheses apply. Allow any sign or
correlation between perturbations. Report the exact readout
join and the perturbed enclosure separately, with outward
reported maxima. Keep every draw and arm. If a bound misses,
distinguish an upper bound over independent perturbations from
a witnessed failure of the unperturbed join.

This trusted replay excludes actual high carry, coefficient
conversion, native polynomial and multiplication errors. It
tests whether the measured upstream values leave headroom under
an ideal successor. It does not implement or qualify an
encrypted successor. The values here do not select parameters
in a deployed encrypted evaluation.

[B271 readouts](271-paid-scale-rms.md) · [B268 output gates](268-live-energy-refresh-spec.md)
