# Batch 276 · Frozen centered-lift carry target

Frozen 2026-12-04 after the B274 dense scout and before the
Lean proof. Lattigo v6.2.0 `ModUp` with active encapsulation
centers the Q0 body using `>= q>>1` and its sparse mask using
`> q>>1`. For positive odd `q`, one body coefficient may be
`−(q+1)/2`. Sparse mask coefficients remain in the symmetric
range bounded by `(q−1)/2` in magnitude. With a ternary secret
of positive weight `w`, a negacyclic coefficient of the lifted
phase `z` satisfies `2|z|≤(w+1)(q−1)+2`. The centered principal
residue `r` satisfies `2|r|≤q−1`. The integer carry `k` is
defined by `z=r+qk`.

Add one optional theorem to the existing `Mollu.AlignedTorus`
namespace. Preserve the existing symmetric theorem interface.
The frozen asymmetric statement is:

```lean
theorem sparse_raise_carry (q w z r k : ℤ) (hq : 0 < q) (hw : 0 < w)
    (phase : z = r + q * k)
    (liftBound : 2 * |z| ≤ (w + 1) * (q - 1) + 2)
    (residueBound : 2 * |r| ≤ q - 1) :
    2 * |k| ≤ w + 1
```

At fixed weight 32 this gives `|k|≤16`. Positivity of `w`
provides the strict inequality using the larger midpoint bound.
The conclusion concerns ideal lifted coefficients immediately
before the sparse-to-dense switching residual and high Trace.
It neither bounds those residuals nor proves Go array semantics
or any security for the sparse secret. A native correspondence
check needs the actual sampler, q0 representation, and key
switch stage outputs. [Pinned ModUp](https://github.com/tuneinsight/lattigo/blob/v6.2.0/circuits/ckks/bootstrapping/evaluator.go#L616)
