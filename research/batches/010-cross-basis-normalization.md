# Batch 010. Frozen cross-basis normalization bound

Frozen 2026-12-02 KST at the Batch 010 baseline before proof development. Let
`F` be a strictly positive dropped auxiliary factor greater than one and
`M` a positive retained modulus. A published stored row under the same target
secret has phase `F · P0 · g · s + η` modulo `F M`, with
`M=Q P0`. Applying the same public scalar to both retained components
normalizes every possible signal only when that scalar undoes the dropped
factor on the signal subgroup, whose modulus is `Q`. The case of a scalar
inverse on all of `M` is sufficient and stronger than needed. The integer
bound below applies with either congruence modulus.

Frozen Lean statement

```lean
theorem unit_error_scalar_lower_bound (factor modulus scalar : ℤ)
    (factor_gt_one : 1 < factor) (modulus_positive : 0 < modulus)
    (inverse : modulus ∣ factor * scalar - 1) :
    modulus - 1 ≤ factor * |scalar|
```

The bound holds for every integer representative of the normalizing scalar,
including the centered one. For a fresh unscaled unit residual it forces
amplification when `factor < modulus − 1`. A witness with
`factor=5, modulus=21, scalar=−4` attains equality. The claim is about a
rank-one public scalar and worst-case residual. It makes no average-noise or
security claim and does not cover component-wise centered lowering. The
minimal early-falsification check includes loss of signal after plain limb
deletion and a viable same-direction center-and-divide control.
