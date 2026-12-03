# Batch 089 independent review

## Observable certificate

For a fixed pair `(u,v)` and output coordinate `k`, the error from
substituting one shared gap polynomial is
`Σ_h w_h(u,v,k) (p(g_h(u,v)) − f(g_h(u,v)))`. Here `w_h` contracts the
head's value difference `V_h(u)−V_h(v)` with the actual row of `W_O`.
The current residual and the common offset from centering the sigmoid
cancel. The columns in the frozen statement are the coupled moments
`Σ_h w_h T_j(g_h/19)`. Including all 17 columns, with `j=0…16`,
covers every shared polynomial of degree at most 16, including its
constant and even terms. The common scale 19 does not change that
polynomial class. The input gaps and output sensitivities here are
the dyadic interpretations of the binary64 model values used to form
the actual receipt. [Frozen target](../batches/089-moment-certificate.md) · [Executable witness](../../experiments/stories_two_token_lut.py)

`certificate_bound` exchanges the two finite sums and subtracts the
annihilated polynomial term. The absolute value followed by the
triangle inequality produces the witness's L1 multiplier.
`refutes_uniform_bound` uses the strict separation to force at least
one sample above budget for each real coefficient vector. There is
no dependence on a numerical optimizer in either implication. The
rational solve and sigmoid enclosures instantiate the hypotheses
outside Lean. A nonzero separating residual rules out a vacuous
zero-weight witness. The first-principles depth consequence uses
degree at most `2^d` after `d` layers of binary ciphertext products
in a single gap variable. This conclusion applies before the
ordinary weighted output map. [Lean statements](../../Mollu/MomentCertificate.lean)

I recomputed the coupled system at the 64 distinct archived rows in
the monomial basis. Using the archived free weights, I solved the
17 pivot equations over rational numbers, checked every moment sum
exactly, and enclosed the sigmoid with adjacent 85-digit Decimal
exponential values. The rounded-down bound was exactly
`4680149412/2^40`, about `0.00425657109372`. It exceeds the frozen
`0.0005` gate. The archive, source and model digests agreed. This
reruns the exact finite witness out of the full numerical experiment.
[Archived witness and pivots](../../benchmarks/batch-089-two-token-lut.json) · [Correctly rounded exponential](https://docs.python.org/3.12/library/decimal.html#decimal.Decimal.exp)

The witness uses unrounded model gaps. It excludes head-specific
functions, different per-head coordinates, cross-head nonlinearities,
and actual switching or codec errors. For a random globally shared
polynomial, every realization has a failing row, but the row can
depend on the draw. The theorem does not give a per-token error tail
or cover input-dependent coefficient choices. A known additive
bound on all modeled output perturbations could be charged against
the separating margin. The review establishes no such noise bound
or cryptographic statement for extracted samples or joint keys.

## Multi-value extraction and cost

In `Z[X]/(X^N+1)`, let `J=1+X+⋯+X^{N−1}` and let `D=(1−X)F` for
one of the public table polynomials. Since `(1−X)J=2`, the shared
test-vector phase `(Δ/2)X^aJ` times `D` gives `Δ X^aF`. The signed
table address `j` corresponds to constant-coefficient extraction
from `X^(−j)F`. The implemented blind-rotation convention must
supply that sign or its equivalent in address encoding. The finite
alias check uses the same realized bin for both returned values.
The test vector and difference-polynomial extraction are the
established Carpov construction described in Algorithm 5. The
workload's table and finite budget give the contribution here.
[Primary multi-value construction](https://d-nb.info/1228596468/34#page=7) · [Finite table design](../batches/089-two-token-logit-lookup.md)

The two output phases share an accumulator error polynomial `e`.
At exact retained gap `g`, the decoded affine error is the extracted
coefficient of `2e(D_A+gD_D)` before other rounding. This justifies
bounding it by `2η (‖D_A‖₁+|g|‖D_D‖₁)` when each torus coefficient
has absolute representative at most `η`. The factor of two matches
the torus output step `2^-17` and table scale `2^16`. Variance
accounting must include the inner product of the two difference
polynomials under a justified coefficient law. The two returned
encryptions share the same noise source. The computed precision
target uses the finite measured sensitivity and margin, leaving
codec, phase-to-index mapping, key switching and the return product
outside this component test.

Independent Decimal generation reproduced the selected coefficient
table's digest. The signed reconstruction matched both table words
at all 9,776 addresses. The exact L1 norms are 65,536 and 32,758.
The squared L2 norms are 29,435,124 and 8,943,662, and the integer
inner product is zero for this table. Uncorrelated equal-variance
accumulator coefficients would therefore yield zero covariance for
these two extracted errors. The covariance conclusion requires that
coefficient law, and independence of the extracted errors still
requires further information. For deterministic accounting, convexity
puts the maximum of `‖D_A+gD_D‖₁` on `[-19,19]` at an endpoint.
The exact maximum is 622,552. This tightens the conditional torus
supremum target from `7.03992e-11` to `7.77932e-11` with the same
recorded feature sensitivity and remaining margin. It is still a
bound on the common-error contribution under the stated assumptions.

With eight heads, rank-one GLWE, one gadget digit and the archived
LWE dimension 820, the optimistic blind-rotation proxy is
214,958,080 expanded row words. The 32 public ring products account
for 262,144 coefficient words at degree 8,192 under the stated
proxy. Real polynomial multiplication and sample extraction also
need representation, transforms or sparse convolution work. The
sum is 65.16% of the modeled CKKS row-word count before conversions.
This is useful screening evidence for the established multi-value
alternative. It supplies neither CPU latency nor matched security
at this unrelated small-profile dimension. Eight extracted source
gaps, sixteen returned LWE samples, compatible packed return,
gadget/bridge keys, and precision under actual masking remain
requirements. Use these conditions to gate an encrypted comparison.
[Raw finite receipt](../../benchmarks/batch-089-two-token-lut.json)

## Reproduce the selected checks

The independent replay used Darwin ARM64 with Python 3.12.10 and
NumPy 2.3.5 and one numerical worker. The following command checks
the archived witness and alternate table using the project replay
functions, without running the whole finite comparison.

```sh
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 \
  .check/b023/python/bin/python - <<'PY'
import json
from pathlib import Path
import numpy as np
from experiments.stories_two_token_lut import exact_dual, shared_mvb
from experiments.stories_two_token_rank import model

r = json.loads(Path('benchmarks/batch-089-two-token-lut.json').read_bytes())
raw = Path('../prune-fhe/build/session-v2/assets/stories260K.bin').read_bytes()
_, wo, values, _, gaps = model(raw)
weighted_values = np.einsum('huc,whc->huw', values, wo.reshape(-1, 8, 8))
assert exact_dual(gaps, weighted_values) == r['exact_dual']
table = r['selected_table']
assert shared_mvb(table, r['max_sum_abs_output_head_sensitivity'],
                  r['B036_lwe_dimension'], r['selected_ckks']) == table['shared_mvb']
PY
```

The Lean review inspected the frozen statements and their proof
source. The separate repository verification record covers kernel
replay and the independent checker.
