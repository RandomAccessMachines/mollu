# Batch 023 normalized projective RMSNorm

Frozen 2026-12-02 against `32726dc` before the encrypted
comparison. The old residual fixture's divergence is a question of
initialization under a public radicand domain. Test whether allocating
a separate common scaling operation buys anything once the other
schedules can use the same public interval.

For positive alpha, d and epsilon, the exact targets are

```lean
theorem projRmsNorm_common_scale {h : ℕ} (n : Fin h → ℝ)
    (d ε a : ℝ) (hd : 0 < d) (hε : 0 < ε) (ha : 0 < a) :
    projRmsNorm (fun i => a * n i) (a * d) ε = projRmsNorm n d ε

theorem rootNewton_iterate_scale (a s z : ℝ) (k : ℕ) :
    (rootNewton s)^[k] (a * z) = a * (rootNewton (a ^ 2 * s))^[k] z
```

Here `rootNewton s y = y * (3 - s * y ^ 2) / 2`. The
second statement applies to exact arithmetic and matches the same
finite polynomial at any iterate. For the positive normalization,
multiply the normalized output by alpha through its numerator.
This is equivalent to using initial value alpha times z on the
original radicand. Relative condition number is invariant.

## Workload and gates

Two encrypted 8-slot real vectors and two corresponding encrypted
positive denominators are supplied to every schedule. Add the two
represented vectors before normalizing. Use public epsilon=1/20,
d1,d2 in [7/4,2], and mean square at most 3/20 for each
numerator. These declarations give
`s_min=epsilon*(7/4)^4` and `s_max=16*(3/20+epsilon)`
after a cross-denominator merge. They choose alpha=1/2 and
normalized initializer 3/2, hence folded initializer 3/4.
The oracle checks the original residual case, the low-denominator
small-vector endpoint and a realization of the upper bound.
The two input encryptions are independent. The low-denominator
fixture also uses distinct numerator values.

Use the exact monotonicity of `t -> t*(3-t)^2/4` on either side
of 1 inside [0,3] to choose a public iteration count. On [0,1],
`3*(1-t)` bounds error from the relative Newton residual
because the output magnitude is at most sqrt(8). Require this
bound below 2e-5 on the advertised scalar domain. The explicit
schedule uses separately tuned reciprocal factorizations for both
input denominators and a tuned root initializer on the explicit
radicand domain. Its plaintext errors, including the reciprocal,
are evaluated separately.

The first implementation used explicit initializer 2. Independent
review found that public initializer 5/2 meets the root error budget
in five iterations instead of six, accounting for the extra
rescale in the first affine step. The recorded comparison uses
this stronger control. The refinement leaves the theorem targets,
domain, and acceptance bounds unchanged.

The arms are explicit inverse then addition, projective with
actual common scalar multiplication and rescaling, and projective
with the scalar folded into the public initializer. All arms
absorb the public first inverse-root iteration into affine
coefficients. The explicit reciprocal uses the degree-seven
product of geometric factors in a public normalized variable
with a small uniform residual on the denominator range.

On the same reduced-size CKKS test context, compare at a common
final Q level by modulus drop and require finite max absolute
error at most 1e-4. Record error against both a high-precision
plaintext Newton/reciprocal oracle and the exact RMSNorm formula.
Record consumed levels before output matching and actual
multiply, rotation and rescale calls. This is a structural
and sampled CPU check without latency or production security
claims. The prior untuned four-step divergence is a separate
diagnostic. If the folded arm absorbs the numerical benefit
at equal or lower cost, reject explicit common scaling as
an algorithmic improvement for this workload.
