# Batch 045 trace the contraction before the next encrypted square

Freeze 2026-12-03 KST after Batch 044. The exact next-square
failure motivates a representation that carries clean encrypted
scores into another nonlinear operation. Use an ordinary
negacyclic base ring `R = Z/q[Y]/(Y^n+1)` and extension
`A = R[X]/(X^m-Y)`. The physical univariate representation of
`A` has degree `m*n`. The secret `s` lies in `R`. Charge the
base dimension and all of its exposed samples separately from
physical extension size.

Write `C_j=(b_j,a_j)` for the independent base-ring ciphertexts
used as extension coefficients and `u_j=b_j+a_j*s` for their
realized phases. Embed a second operand as `sum_j w_j C_j X^(-j)`
and the first as `sum_i C_i X^i`. Here each `w_j` is public in
`R` and multiplication by `X^(-j)` uses `X^m=Y` with the
negacyclic wrap sign. For every pair of indices from `[0,m)`,
the grade-zero projection of `X^(i-j)` is zero unless `i=j`.
The product under `[1,s,s^2]` therefore projects to the three
coefficients of `sum_j w_j*(b_j+a_j*s)^2`. Add the independent
public linear contribution and bias for the full quadratic
model. A subsequent base-ring square consumes the clean phase.

Direct contraction computes these same three component
polynomials from the original coefficient rows. It is a required
control. A materialized extension profile includes every base
inverse NTT, coefficient permutation, extension NTT, product,
inverse NTT, projection and base NTT used at the boundary.
An evaluation-domain variant takes the average of the `m`
extended evaluations above each base root. Match the roots
by testing their `m`th powers. This removes the last extension
inverse NTT and base NTT. Record the index table and test the
same exact equality. Compare all three approaches on the same
realized inputs and keep the next square inside the timers. The abstract
ring argument covers exact arithmetic and leaves precision,
security, normalization and runtime to separate evidence.

## Frozen Lean targets

`Mollu.TraceContinuation.project_phase` takes commutative ring
`R`, an `R`-module `A`, an `R`-linear map `project : A →ₗ[R] R`,
secret `s : R`, and a finite family `coeff`. It states equality
between projecting `sum_j s^(power j) • coeff j` and summing
`s^(power j)*project(coeff j)`. Powers may be arbitrary natural
numbers. The linearity premise represents a base-ring projection.

`Mollu.TraceContinuation.contract_square_phase` takes finite
families `body`, `mask`, `linear`, `quadratic` in `R` and ring
elements `bias`, `s`. It states that evaluation of the three
contracted coefficient sums at `[1,s,s²]` equals
`bias + sum_j (linear j*(body j+mask j*s) +
quadratic j*(body j+mask j*s)^2)`.

`Mollu.TraceContinuation.full_secret_projection` takes a function
`project : A → A` over a monoid `A`. If `project 1 = 1` and
`project (a*s) = project a*s` for all `a,s`, then `project a = a`
for every `a`. Include an exact example where grade-zero
projection fails to commute with a full-extension secret.

## Gates

- Replay random finite cases with `n=8`, `m=4` and `q=257`. Use
  independently drawn errors and exact actual phases. Verify
  extension/direct output equality, the declared clean score
  and the subsequent degree-four phase. Include an explicit
  failure witness for projecting under a non-base secret.
- Test the kernel at base degree 4096 with matched moduli and
  extension widths 4 and 16. Use authentic RLWE input rows.
  Cross-check all three projected components before comparing
  downstream outputs. Count physical input and output bytes,
  all temporaries and reused material. Compare serial host
  timings diagnostically unless a maintained reservation
  establishes eligibility. Each width uses six fresh keys,
  all six three-arm orders, two warmups and eight timed repeats
  per arm of its realized block input.
- Screen the input wire and work crossover against a strong
  slot layout and a direct feature-column layout before advancing
  a full two-stage trained model. For the full model allow a
  hybrid `m` with SIMD over the remaining features and keep each
  phase of preprocessing and encryption in the comparison.

The evaluator only sees symmetric ciphertexts and deterministic
public computations for this kernel. Independent masks and errors
in the extension coefficients give `m` base-ring samples per
request under one key. Count all of those samples in any attack
model. Key-switched continuations need separate exposure accounting.
[Gentry–Lee trace](https://eprint.iacr.org/2025/1935) ·
[HERMES module packing](https://eprint.iacr.org/2023/1244) ·
[MOAI column packing](https://eprint.iacr.org/2025/991)
