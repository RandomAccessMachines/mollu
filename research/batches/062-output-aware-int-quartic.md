# Batch 062 output-aware integer quartics

Fitting separate quartic gates to the block's final outputs reduced the
tested exact centered width from the Batch 055 model's 115 bits to 71 bits.
The 71-bit model fit two 36-bit batching fields and passed calibration.
Its worst held-out row missed the 15% error limit by a wide margin. A second
74-bit fit also failed that limit. Close both profiles before encryption.
[Batch 055 exact width](055-degree-eight-exact-width.md) ·
[Batch 062 receipt](../../benchmarks/batch-062-stories-ffn-output-quartic.json) ·
[Independent replay](../reviews/batch-062-independent.md)

## Question and method

Keep the same pretrained Stories260K layer-zero FFN, normalized input,
three public projections and 64 coordinates before the residual. Batch 050
fit the channel-specific quadratic at the intermediate gate product and
kept its quartic shared. This screen asks whether fitting a quartic
per channel after quantizing the three maps can meet the output gate at
much smaller field widths. Use only the first four Batch 050 contexts
for fitting. Apply the locked fits to the 256 Batch 054 held-out rows.
This cohort was already reported for other models. The files for these
two quartics were locked before scoring either on it.
[Batch 050 families](050-stories-ffn-feasibility.md) ·
[Batch 054 cohort](054-fresh-degree-eight-ffn.md)

For quantized integer gate and up projections `G_j,U_j`, use exactly
`U_j(A_j + D G_j/(2 Sx Sg) + B_j G_j² + C_j G_j²(G_j²−1)/12)`.
The coefficients and the dyadic denominator `D` are public and fixed.
Retain the original half-linear part. The quartic basis is integral
since `12` divides `G²(G−1)(G+1)` for every integer `G`. Evaluate the
down projection and drop deterministic common integer factors. In each
output, center the reduced integer at the calibration extrema's integer
midpoint. Recoding a released integer adds back the center, restores the
corresponding fixed divisor and divides by `D Sx Sw²`. The width is
`2 max |numerator−center| + 1` over all coordinates. Keep those centers on the
held-out split as well.

On calibration, weight each output row by its relative error denominator.
Use an interval-interpolated shared SiLU quartic as the ridge prior.
The Gram entry coupling coefficients for channels `j,k` equals their
weighted feature inner product times the inner product of the corresponding
down-matrix columns. This permits the output-aware fit without constructing
all output-by-parameter feature rows. Four bounded reweightings emphasize
poorly fitted output rows. This is a finite search with a numerical fit and
exact signed numerator replay.

The uncoupled family tries the scale triples `(16,32,64)`, `(16,64,128)`,
`(32,32,128)`, `(32,64,128)`, `(64,32,128)` and `(32,64,256)`. At each
of four ridge strengths and five fitting steps, use the first dyadic
denominator through `2^55` meeting the inherited 4% aggregate and 12%
worst-row calibration reserves. Twenty profiles pass that check. None
fit the two largest 36-bit primes congruent to 1 modulo 16,384, namely
`68719230977` and `68718428161`. Their exact product is
`4722277537172140343297`. Lock the passing profile of least exact width
as a separate 74-bit fidelity control.

The compensation family uses the same gate circuit. Hold the field budget
fixed. At scales `(32,64,128)`, try `D=2^49,2^50`. At `(32,64,256)`,
try `D=2^47,2^48`. Eliminate the lower coefficients through their
conditional least-squares solution, round the real quartic coefficients
to their integer lattice, and perform four cyclic coordinate minimization
sweeps on the reduced quadratic. Refit and lower the constant and quadratic
terms for that chosen quartic code. The discrete search makes no global
optimality claim. It adds no circuit product or map. The field circuit
would use two squares, the up product, channel-wise public diagonals and
the existing down projection. No ciphertext parameters or noise estimates
are selected by this screen.

Require both calibration fidelity and field capacity to admit the
compensated arm. Select by minimum exact calibration width, then minimum
reserve-normalized gate score and roster order. Apply the same tie rules
to the separate fidelity control. The original uncoupled calibration SHA-256
is `1f3a1ad1e3b864675356da0916b02fc96633927bb74b36004d7c9c3b050e759f`.
Both final choices were recorded in the lock with SHA-256
`31a3daa3934a7fcc5c49ac02363c6ff1c2fda1ae47c10ee4995ed5d8e026bba6`
before opening the held-out replay. The standalone script reconstructs the
selected integer programs and checks their exact digests and widths.

## Result and disposition

| Frozen profile | Calibration aggregate / worst | Held-out aggregate / worst | Combined width | Worst held-out row |
|---|---:|---:|---:|---:|
| Uncoupled `32,64,256`, `D=2^50` | 3.090% / 7.313% | 3.711% / 48.924% | 74 bits | 81 |
| Compensated `32,64,128`, `D=2^49` | 3.843% / 10.082% | 4.700% / 56.890% | 71 bits | 209 |

The compensation family admits 28 of 80 calibration profiles. Its selected
fit changes 115 of 172 quartic codes from the initial nearest rounding.
Its calibration-fixed centers require exactly
`1589948327870018682975` integers in both splits combined. The separate
fidelity control requires `12533137204936666622381`. The receipt gives
the signed witnesses at output coordinate 51 in both arms. In the
compensated arm, calibration row 3 and held-out row 67 both have centered
integer `−794974163935009341487`. The rows in the table are zero-based
within the held-out split.

At the same quantized projections, replacing the fitted quartics with
true SiLU attains worst-row errors of 12.62% and 13.33%, respectively.
The uncoupled quartic before integer code rounding already misses the
worst row at 48.74%. The reduced-width fit and the rounding compensation
are useful calibration results. Their fidelity failure rules them out
on this held-out cohort. The three-small-field encrypted alternative stays
closed for this profile. No encrypted evaluation, performance result,
security estimate, or general quartic impossibility follows.
[Batch 062 receipt](../../benchmarks/batch-062-stories-ffn-output-quartic.json)

## Replay

Use Python 3.12.10 and NumPy 2.3.5 for the recorded run. The retained
normalized lock contains the exact signed coefficients, fixed divisors
and centers for both selected programs. Its SHA-256 is
`c7f978cbcdb38f7934473ae23e1416332e084065979807182fde692ffdacd73d`.
With the exact Batch 054 capture it replays the decision without fitting.
The original Batch 050 and Batch 054 capture manifests are embedded
under `capture` and `new_capture` in the respective benchmark reports.
Serializing those objects with sorted keys, two-space indentation and a
trailing newline restores the manifests if a recapture changes the host
metadata. The loader checks the two binary tensor hashes.
[Retained replay lock](../../benchmarks/batch-062-stories-ffn-output-quartic-lock.json) ·
[Batch 050 capture](../decisions/batch-050.md#reproduction-and-decision) ·
[Batch 054 capture](../decisions/batch-054.md)

```sh
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1
python3 -m experiments.stories_ffn_output_quartic self-test
python3 -m experiments.stories_ffn_output_quartic evaluate \
  benchmarks/batch-062-stories-ffn-output-quartic-lock.json \
  .check/b054/fresh/stories260k-ffn-trace.json \
  --check benchmarks/batch-062-stories-ffn-output-quartic.json
```

Repeat fitting from the first calibration cohort with the original
capture and the same thread settings.

```sh
mkdir -p .check/b062
python3 -m experiments.stories_ffn_output_quartic calibrate \
  .check/b050/stories260k-ffn-trace.json --out .check/b062/calibration.json
```

Exact regeneration of the fit across BLAS implementations remains
unverified. The locked replay uses exact integer code and capacity checks
with the numerical tolerance confined to model-error metrics.
