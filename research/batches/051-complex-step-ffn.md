# Batch 051 integrated polynomial for a gated feed-forward block

Frozen on 2026-12-03 KST before calibration scoring or fresh
context capture. Use the same pinned Stories260K checkpoint,
layer zero, normalized 64-coordinate input, and full 64 outputs
before the residual as Batch 050. All three projections are
evaluated inside the workload. The finite output gates remain
5% relative Frobenius error and 15% worst-row relative L2 with
the denominator floor of `2^-20`.
[Previous contract](050-stories-ffn-feasibility.md)

## Model selection

Reuse the four Batch 050 calibration contexts. Freeze four new
contexts before capture. Report the full new 256-row cohort and
its subset whose exact feature bytes appear in neither original
split. The context is the natural sampling unit.

Normalize the gate coordinate by 5 and fix the degree-one
coefficient to 5/2. Fit a shared even Chebyshev correction to
the complete block outputs, with candidate degrees 4, 6, 8,
10 and 12. Use an unweighted least-squares fit, a relative
row-weighted fit and the final fit after 12 fixed multiplicative
reweighting iterations from the latter. For weights in the
normal equations, multiply each relative-row weight by the
square root of its adjusted relative error, normalize by
the largest weight, and floor at `2^-20`. Choose the lowest
degree satisfying calibration reserve gates 4% aggregate and
12% worst row. Break ties by the smaller maximum of the
normalized reserve-gate ratios, then the fixed policy order.
Select using calibration only.

Let the fitted polynomial be `P(t)` with `t = W1 x / 5`.
Let `F` be its real polynomial antiderivative with `F(0)=0`.
Serialize both Chebyshev coefficient arrays as binary64 and
check the derivative after export. Freeze the largest dyadic
step in `{1/4,1/8,...,1/256}` for which the calibration
complex-step result differs from the separated polynomial
by at most 0.6% aggregate and 2% worst row, in units normalized
against the original model output. Require the complex-step
calibration result itself to pass both reserved gates.
No fit or step selection uses the new contexts. Stop the
encrypted attempt if no fit or step passes, or if the frozen
separated or stepped polynomial misses the original gates on
the new cohort.

## Candidate and controls

Use one complex projection `Z = (W1/5 + i ε W3)x`.
Evaluate the integrated polynomial and the public down map.
The terminal release is `Im(W2 F(Z)) / ε`. A real encrypted
output at the same boundary uses one conjugation and the
factor `-i/(2ε)`. Charge that key and operation as a separate
arm. Terminal release gives the client the complementary
component of the deterministic public-model computation.
The contract has public weights and a client-owned input.

Use a standard CKKS control with optimized packed rectangular
linear transforms and a shared hoisted W1/W3 evaluation,
then the same fitted `P`, the encrypted up product and W2.
Also admit the more direct real control that starts from
`W1/5+iW3`, splits the result using one conjugation and
evaluates the separated gate. An optimized balanced
real-gated polynomial can use the same algebraic depth as
the new path. Record actual rescale levels and primitive
counts, and distinguish any gain over the stock polynomial
schedule from a gain over that stronger control.

The active output lanes, available input rows, physical ring,
precision target and output level must match. Test a common
ordered Q/P basis before claiming a profile reduction. A
prefix-tuned or real-CI comparator has a separate transcript
and known parameter that must be recorded. Keep the actual
complex error before division separate from model fidelity.
Division through the representation amplifies an imaginary
ciphertext error by `1/ε`. Uniform CKKS correctness,
approximate-decryption security and joint evaluation-key
security remain separate obligations.

Use four independently generated key blocks with two distinct
fresh batches of width 32 per block if feasible. Use a
disjoint equal-shape warmup in each arm, balanced order,
fixed one-worker timing and paired inputs. Predeclare any
reduced pilot as such. Include encryption, complete server
evaluation, decryption and release in the primary latency.
Measure key generation, prepared public operands, actual
serialized material, peak memory where available and
allocation separately. A speed gain requires at least 5%
lower paired median and an improvement in each key block.
A cheaper deployment also requires a measured nonlatency
saving without increasing total key material or traffic.
Reserve the shared host before making an eligible timing
claim. Keep any measurements without an eligible window
diagnostic.

The exact-integer screen reuses the passed FFN contract.
Compare direct dyadic numerator capacity against a public
integer-valued basis if one can reduce the CRT lane demand.
Include every plaintext modulus, ciphertext prefix, key bank
and release step before projecting an alternative cost.

For the integer-basis screen use input scales 16, 32, 64, 128,
gate-weight scales 32, 64, 128, 256, 512, and a common up and
down weight scale in 128, 256, 512, 1024. For each basis and
triplet, pick the first dyadic activation denominator preserving
the leading term and passing the calibration reserve. Use the
same nearest-even rule and credit exact fixed factors to both.
Choose the smallest centered calibration width per basis and
transfer those fixed programs and centers to the fresh split.
Report capacities for 40, 45, 50, 55 and 60-bit batching prime
caps. Curve fitting, exact modular evaluation and deployment
qualification have separate tests in this comparison.

## Frozen arithmetic target

For every natural power `n` and real `x,h`, the imaginary
component of `(x + i*h)^n` is the finite sum, over
`j = 0,...,n`, of zero when `j % 2 ≠ 1` and
`(-1)^(j/2) * choose(n,j) * x^(n-j) * h^j` otherwise.
The consumed formula for a real-coefficient `F) follows
by linearity on coefficients. The terms with `j=1` give
`h*F'(x)` and those with `j≥3` give the finite error
polynomial. The theorem concerns exact complex arithmetic.
Compute the coefficient tail bound by exact rational arithmetic
on the exported binary64 coefficients. Use `|t| ≤ 1` and
`|U| ≤ 8` for the public box, and report an absolute down-map
error bound under those domain hypotheses.

Squire–Trapp and Martins–Sturdza–Alonso establish the
complex-step derivative. SPA establishes the odd/even SiLU
approximation. nGraph-HE2 is a close precedent for using
both complex CKKS components. The hypothesis here is a more
specific contraction of a gated public FFN with a holomorphic
evaluation and final projection. Novelty remains provisional.
[Complex-step derivative](https://doi.org/10.1145/838250.838251) ·
[SPA §§3–5](https://arxiv.org/html/2610.32065v1#S3) ·
[nGraph-HE2 §3.1](https://arxiv.org/pdf/1908.04172)
