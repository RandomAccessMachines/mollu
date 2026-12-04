# Batch 272 · Fused inverse RMS scalar specification

Frozen on 2026-12-04 before fitting or evaluation. This is a CPU scalar
experiment and issues no evaluation keys.

## Contract

The input is the Batch 269 coefficient-ready chart. Let `e` range over the
complete real interval `[-1,1]`, `I` range over the integers `[-16,16]`, and
`a = 7·2^102 / (36028797017456641·9007199253921793)`. The exact target is
`g(e) = 8/sqrt(9+7e)` at the modeled phase `x = I+a·e`. The principal-angle
identity uses `2πa < π/2`. B269's native coefficient-ingress and physical lift
remain separate obligations. [B269 specification at 6b0e360](https://github.com/RandomAccessMachines/mollu/blob/6b0e36006b3001bfe82ba3fe8fb30bd930263981/research/batches/269-periodic-rms-spec.md)

Use the B268 archived `(64,3,7)` export verbatim, selecting array index 47
and validating the receipt's SHA-256
`80c851458a8bda7c430a3d12bb030c4afaf9f88d0cf1cafc567f6790531114ab`.
Its exact dyadic Chebyshev array of degree 63 takes `(x−1/4)/18` and its
three double-angle steps use `2v²−1`. Retain the scaling of this profile
while removing the arcsine stage. Constructing a stock profile with the
inverse degree set to zero can change the shared cosine coefficients and
the double-angle constants. [Stock v6.2.0 EvalMod](https://github.com/tuneinsight/lattigo/blob/v6.2.0/circuits/ckks/mod1/mod1_evaluator.go#L89-L139)

The comparison keeps the same unscaled stock sine. The control uses the
exported degree-seven arcsine with its actual QDiff, converts the result
into `e` units by dividing by `a·QDiff`, and applies B170's degree-15
Chebyshev inverse RMS. Pin that coefficient receipt to SHA-256
`70be323f1dfa606ff906491ae228bd5b3923b066fea0043fa0f8a3f8dd2c2a9e`.
Report the ideal arcsine followed by that same degree-15 polynomial as an
additional accuracy control. Neither control measures native execution.

## Fit, checks and decision

Fit `h(s) = 8/sqrt(9+7·asin(s)/(2πa))` on `[-41/64,41/64]`, with no later
domain or budget changes, by interpolation at degree-plus-one first-kind
Chebyshev nodes. Use binary64 fitting and degrees `5,7,11,15,23,31` in
that order. Convert the resulting dyadic Chebyshev coefficients to monomial
coefficients exactly. Quantize the actual power basis to nearest-even
multiples of `2^-40`. Store both arrays so the arithmetic replay does not
depend on identical platform trigonometric calls. Record the largest power
coefficient and the sum of absolute monomial contributions on the fit
interval.

Check the stock base cosine on 2,048 uniform cells in `e` per sector.
Check each `P−h` on 4,096 uniform cells in `s`. Outward fixed-point
intervals enclose the grid residuals. A second-derivative bound and the
linear-interpolation remainder `step²·sup|f''|/8` cover gaps. The exact
transcendental targets use rational Taylor enclosures and a directed square
root. Propagate the stock cosine bound through its three actual
double-angle operations and then through `h` with an explicit Lipschitz
bound on the guard interval. Verify that the complete stock output lies
within the fitting interval. Both separate controls receive the same
phase grid. Their recorded binary64 errors are descriptive grid results.

Choose the lowest-depth, then lowest-degree, fit whose ideal scalar
composite bound is at most `5·10^-4` in absolute inverse units. Preserve
failed fits and their witnesses. A failed fit rules out the tested
coefficient array under the observed witness and cannot exclude all
polynomials of that degree. If none qualifies, stop this candidate.
Compare polynomial depth to the sum of the stock inverse depth 3 and the
B170 inverse RMS depth 4. Count common sine and any common scaling
separately. A stock evaluator and fixed parameter literal may reserve more
levels, and a neighboring conversion may still cost a level. No inference
about native error, performance, security, or certified catalog admission
follows from the scalar screen.

The coefficient-ready shape could omit the high final slot-to-coefficient
transform in both this schedule and the separate control. Its low
diagonal map, sparse raised trace, coefficient-to-slot transform and
final residual multiplication must still be accounted for. The closest
prior approach is functional CKKS with coefficient input and periodic
function evaluation. The open question here is whether the frozen RMS
chart and stock sine support a cheaper polynomial within the declared
real error budget. [Alexandru, Kim and Polyakov, §3.1](https://opencryptology.org/2024/1623/versions/20260428T172000Z.pdf#page=15)
