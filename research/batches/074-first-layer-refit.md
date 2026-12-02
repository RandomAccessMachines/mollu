# Batch 074 wider degree-eight gate for first-token composition

Freeze the public fits and acceptance rules at `39bd0d3` before
producing a new fit or screening it. Batch 073's public maximum gate
magnitude was approximately 5.395. Use the symmetric interval
`[-5.5, 5.5]` and retain the degree-eight blocked complex-step circuit
and step `1/64`. Interpolate the even function
`SiLU(5.5*t) - 5.5*t/2` at the nine Chebyshev roots. Keep only the
even coefficients, set the linear coefficient to `5.5/2`, and use
the existing antiderivative export. This fit is fixed independently
of the two evaluation rosters. Use the archived degree-eight fit and
the direct real form of the new fit as controls.
[Batch 073 boundary](073-first-token-domain.md) · [Earlier fit](../decisions/batch-054.md)

Evaluate every public vocabulary token at position zero with the
actual first-layer predecessor, and the previous held-out sequence
rows in the pinned Batch 054 input fixture. Use the original FFN
weights and binary64 SiLU reference. Each candidate must stay within
5% aggregate and 15% maximum relative error on each roster. Report
observed fit intervals and the offending rows along with the error.
Record the repeated BOS cross-check and the exact source and artifact
digests.

Before building the encrypted composition, evaluate one additional
fixed circuit. For the two actual RMSNorm energies including epsilon,
take public intervals `[0.03, 0.16]` and `[0.06, 0.22]` from the
outward rounding of the Batch 073 screen. Interpolate `s^(-1/2)` at
eleven Chebyshev roots on each interval. Fuse each fixed learned
normalization weight into the following public matrix. Compare each
observed approximate stage to the exact-form floating reference.
Require the two fitted RMSNorm inputs to lie inside their design
intervals, and both isolated FFN and residual-added layer outputs to
pass the same 5% and 15% gates on the full public vocabulary. Feed
the passing approximation to Batch 075. A miss stops this profile
before encrypted timing. These are finite numerical tests.
[Position-zero C reference](../reviews/batch-073-independent.md) · [Lattigo polynomial evaluator v6.2.0](https://github.com/tuneinsight/lattigo/blob/v6.2.0/circuits/ckks/polynomial/polynomial_evaluator.go#L33-L58) · [EncryptedLLM normalization and polynomial evaluation](https://proceedings.mlr.press/v267/de-castro25a.html)

## Decision

The same-degree complex-step fit passes both rosters. Its aggregate
and worst relative errors are `0.4704%` and `10.4937%` for all 512
first-token inputs, and `1.0637%` and `10.0220%` on the 256 prior
held-out sequence rows. The domain came from Batch 073's vocabulary
screen. The fixed interpolation uses analytic nodes and the
original weights. It never optimizes roster output errors.

Both fitted normalization energies stay in their specified
intervals. The maximum unweighted pre-FFN normalization deviation
in the clear computation is `3.422e-5`. At the complete
residual-added clear layer, aggregate relative error is `0.4752%`
and worst relative error is `4.0653%`. The positive result licenses
an encrypted test of this graph. It supplies no cryptographic
precision bound for the native polynomial engine.
[Raw numerical receipt](../../benchmarks/batch-074-first-layer-refit.json) · [Independent all-token C check](../reviews/batches-074-075-independent.md)

Generate the figure and the exact backend fixture in the pinned
numerical environment with the [Batch 054 source fixture](../decisions/batch-054.md#replay).

~~~sh
mkdir -p .check/b075
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 \
  python3 -m experiments.stories_first_layer_fit \
    --checkpoint ../prune-fhe/build/session-v2/assets/stories260K.bin \
    --fixture .check/b054/encrypted-fixture.json \
    --composition-fixture .check/b075/composition-fixture.json
~~~
