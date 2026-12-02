# Batch 023 repair and normalized RMSNorm

The audit baseline is `32726dc24c1d9084375489f883c11f2131a2688b`.
Historical receipts and theorem interfaces are preserved.

| Finding | Disposition | Evidence |
| --- | --- | --- |
| Ubuntu failed to import NumPy in run 46890284290 | Dependency setup fixed with pinned Python 3.12.10 and NumPy 2.3.5. The original macOS job was cancelled. | [Original run](https://github.com/RandomAccessMachines/mollu/actions/runs/46890284290) · [Workflow](../../.github/workflows/verify.yml) |
| Sampled floating output was tested as exact JSON | Fixed. Batch 020 retains exact degree choices and recurrences. Named sampled quantities have explicit absolute regression tolerances. macOS NumPy 2.3.2 and 2.3.5 reproduced the archived depth decisions. The reported float drift did not reproduce there. | [Comparator](../../experiments/projective_rmsnorm.py) · [Versioned numerical receipt](../../benchmarks/batch-020-projective-rmsnorm-regression.json) |
| NaN, infinity and unchecked backend operation errors | Fixed in the affected CKKS checks. Focused tests reject nonfinite input and output, and arithmetic, encoding, decoding and rescaling errors are checked. | [Accuracy tests](../../experiments/ckks/batches_accuracy_test.go) · [Stage tests](../../experiments/ckks/certified_precision_test.go) |
| CI refresh timing and Chebyshev depth claims | Reclassified. Batch 019 uses stock CI-to-Standard-to-CI refresh, with the public affine encodings charged in fixed-order single shots. Batch 020 Chebyshev depth is modeled over selected degrees on a finite grid. Its encrypted Newton runs are separate. | [Corrected scope](batches-019-022.md) |
| EvalMod ratio and surrogate polynomial diverged from Go | Fixed. Explicit `LogMessageRatio=8`, ScaleDown `2^47`, and exact realized coefficients and constants replace the old `1/32768` scalar model. Source and body hashes bind the analysis and live replay. | [Go profile](../../benchmarks/batch-021-realized-profile.json) · [Outward enclosure](../../benchmarks/batch-021-realized-precision.json) |
| Wrapping witness and stage accuracy were unbound | Fixed at sampled scope. The original amplitude near 16384 reaches an integer coordinate. The rebuilt amplitude near 128 reaches a half-integer. The half case is outside the unit complex input contract. | [Stage receipt](../../benchmarks/batch-021-realized-stages.json) |
| A tail-ineligible diagnostic mode could win | Fixed. Admission checks compatibility, domain, output, error, failure bound and event scope, and evidence class before Lean cost selection. The historical small estimate `0.0012336232536552878` exceeds `2^-40`. Both strict requests select nothing. | [Admission and replay](../../benchmarks/batch-021-realized-precision.json) |
| Asymmetric exposures and Bossuat inputs were misstated | Fixed. The live asymmetric bank uses `log₂(QP)=857.585230`, with 132.05 raw and 129.75 adjusted local bits. Table 5.2 uses `106,214,430,868`. | [Exposure audit](../reviews/batch-022-exposure-correction.md) |
| Infeasible sparse primal and dual estimates were returned | Fixed. Infeasible endpoints are unavailable, and the modeled MITM-hybrid minimum remains 130.74 raw and 128.44 adjusted bits. | [Search regressions](../../experiments/test_security_exposure.py) |
| External estimation and joint key security | Pinned external ordinary-LWE estimation was executed. Finite dense primal results cross-check the broad scale of local estimates. Sparse ring-aware analysis, dual coverage and joint circular/KDM security remain open. | [Exact inputs, attack statuses and results](../../benchmarks/batch-022-external-sage.json) |

## Precision scope

The Go manifest inventories exact primes, public samplers and row
families, input and stage scales, and the executed real polynomial and
scalings. The audited parent and source fingerprints identify the
working source independently of the archive hash. Linux AMD64 realizes
a one-bit difference in the double-angle root relative to ARM64 that
changes 16 Chebyshev coefficients. The two exact archives give the same
ceiling in integer error units. [AMD64 profile](../../benchmarks/batch-021-realized-profile-linux-amd64.json) ·
[AMD64 enclosure](../../benchmarks/batch-021-realized-precision-linux-amd64.json) ·
[AMD64 samples](../../benchmarks/batch-021-realized-stages-linux-amd64.json)

The Python
enclosure uses outward-rounded dyadic operations and an enclosed
second-derivative interpolation cushion. Over all 33 declared
wrap intervals with radius approximately `1/256`, the ideal scalar
polynomial-to-sine error is at most `1509398590/10^12`, with a
wrapped-edge lower witness above `0.001507`. These are normalized scalar
units. The three unit-domain complex encrypted fixtures measured max
output errors from `1.73e-6` to `7.94e-5`. Their stage checks cover the
normalization and retained ModRaise, CtS, EvalMod, StC and output
coordinates under the documented units. The out-of-contract boundary
fixture supplies distinct experimental evidence from the ideal sine
theorem. `NUM-07` remains conditional. `NUM-03` stays open and the
certified backend catalog remains empty. [Specification](../batches/021-certified-precision-spec.md)

## Normalized projective RMSNorm

Lean proves positive common-scale invariance and exact conjugacy of
every finite Newton iterate. The public interval fixes the scaling
choice. In the original residual plaintext fixture, four untuned
iterations diverged, while the same four iterations after common
scaling by one half converge on that input. The exact polynomial
benefit can equally be obtained from a folded initializer. The
encrypted comparison requires the same output tolerance on the
residual, low-denominator and upper-radicand fixtures. The direct
control uses factorized reciprocals and the stronger public initializer
found in review. [Frozen scope](../batches/023-normalized-projective.md) ·
[Exact oracle](../../benchmarks/batch-023-projective-normalized-oracle.json)

| Encrypted schedule | Levels consumed before matching | Ciphertext multiplies | Scalar multiplies | Rescales | Max complex error |
| --- | ---: | ---: | ---: | ---: | ---: |
| Explicit normalization and addition | 21 | 24 | 14 | 34 | `9.14e-8` |
| Projective with physical common scaling | 18 | 18 | 13 | 27 | `5.06e-6` |
| Projective with folded initializer | 17 | 18 | 11 | 25 | `6.75e-6` |

All arms use three rotations and the same reduced-size CKKS profile.
They pass the `1e-4` sampled gate at common output level 10. The folded
arm saves one level and two scalar multiply/rescale pairs against
physical scaling. Reject the tested physical multiply-and-rescale
normalization as an independent improvement for this workload.
Retain the counted savings of the
projective schedule against the specified tuned direct control.
Common scaling preserves the interval condition number. The experiment
supplies neither a latency claim nor a general optimality,
production-security or uniform CKKS claim. [Encrypted receipt](../../benchmarks/batch-023-projective-normalized-ckks.json)

## Verification and next decision

`tools/verify.sh` replays the pinned scalar analysis, exact Lean
interfaces, sampled numerical comparisons, observer regressions and
Go correctness tests. `tools/check-independent.sh` replays the theorem
targets through nanoda. Both commands passed locally on macOS ARM64
with Go 1.25.2, Python 3.12.10 and NumPy 2.3.5 for the numerical replay.
The full gate ran 66 Python tests and checked all 128 registered
interfaces against 529 axiom-audited theorems. Nanoda checked 32,062
exported declarations. The Go suite also ran in Linux ARM64 Ubuntu 24.04
and Linux AMD64 Debian containers. All 23 execution-provenance tests
ran in the AMD64 container with Python 3.11.2 as a separate observer check.
The estimator commands and limits are in the
[exposure review](../reviews/batch-022-exposure-correction.md).
The cases use fresh cryptographic keys, so their sampled errors need
not be bit-identical. No timing campaign was run.

```sh
python3 -m pip install -r requirements.txt
tools/verify.sh
tools/check-independent.sh
(cd experiments/ckks && GOMAXPROCS=2 go test -count=1 -run '^TestNormalizedProjectiveRMSNorm$' -v)
```

The independent precision review reran the Go stage checks and checked
the outer-wrap witness with a separate high-precision recurrence.
The security review reran the exposure tests and scanned block sizes
2 through 3000 to test the search endpoints. It also identified the need
to distinguish ordinary row counts for grouped and mixed exposures in
the external run. The RMSNorm review strengthened the direct initializer
and checked the exact and sampled receipts against the same public
contract.

The next experiment varies only the realized CosDiscrete degree from
30 to 32 at ratio 256. Enclose the new exported scalar recurrence on
the same 33 wrap intervals and report its level cost. The test asks
whether approximation can improve at the observed wrapped edge before
attempting a backend tail or complex output certificate.
