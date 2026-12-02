# Batch 068 one complex-linear projection rank obstruction

Frozen on 2026-12-03 KST before computing the rank of the captured
weights. Batch 067 can use 32 complex input positions for 64 real
coordinates by evaluating both a complex-linear term and a conjugate
term. Test whether a single complex-linear term can perform the
paired gate/up map even with input preprocessing by a real encoder.
[Single-token experiment](067-single-query-trace-ffn.md)

Write `w_i=W1[:,i]/5 + i·W3[:,i]/64` for the paired
affine columns. If a fixed complex-linear map L from k complex
coordinates produces the exact columns on input basis probes,
their complex span is contained in the image of L. Independent
columns therefore require k at least their count. This permits
arbitrary preprocessing of each real input before evaluating L.
It assumes each requested paired column is recovered before the
activation. It does not bound approximate fitting, nonlinear
operations on an alternative encoding, or cost after packing.

Freeze one general theorem parameterized by a field. The weights
are exact binary32 rational values, and both public scales are
rational. Use a square root of minus one in a public prime field
and compute a nonzero minor as an exact rank witness. Verify
primality, denominator units and the determinant in two ways.
Nonzero modular determinant implies the rational complex
determinant was nonzero. Link the actual row set and public weight
digest. Rank evidence is for the specified checkpoint.

~~~lean
theorem independent_columns_require_coordinates
    {K : Type*} [Field K] (n k h : ℕ)
    (map : (Fin k → K) →ₗ[K] (Fin h → K))
    (encoded : Fin n → Fin k → K) (column : Fin n → Fin h → K)
    (factorization : ∀ i, map (encoded i) = column i)
    (independent : LinearIndependent K column) :
    n ≤ k
~~~

Real-linear maps can be decomposed into a complex-linear term and a
conjugate term. The lower bound concerns removing every non-complex-
linear operation while keeping the exact affine observations. It
leaves the explicit conjugate schedule available for measurement.
