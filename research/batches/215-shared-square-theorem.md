# Batch 215 · Reuse of the linearization of a shifted square

Frozen 2026-12-04 KST against `ff0f9b57a479f20fe8f7ad69085c89bfced906a8`.
Fix any commutative ring, an affine ciphertext `(c_0,c_1)`, and a
deterministic correction `r` that maps the third coordinate to an
affine pair. Ordinary squaring and that correction give
`(c_0²,c_1·2c_0)+r(c_1²)`. For a scalar offset `k` added to the first
coordinate, prove that directly squaring and correcting the shifted
pair equals adding `(2k c_0+k²,2k c_1)` to the already corrected
unshifted square. Both components of the resulting pair are equal.
The correction is the same function of `c_1²` in both cases. The
claim makes no linearity assumption about `r`.

The native B215 test must obtain `k` from the actual represented
constant at the input scale, use the same relinearization material
and set the squared scale before bit comparisons. Rescale and the
post-rescale monic-factor constant use the existing code. The proof
concerns the exact residues. It does not by itself establish word
representation, codec, numeric accuracy, or runtime equivalence.
[Scalar receiver control](209-scalar-metadata.md) ·
[Measured scalar deployment](210-isolated-first-block.md)
