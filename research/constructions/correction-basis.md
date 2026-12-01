# Switching a shared quadratic correction basis

## Abstract

FHE-009 isolates the higher-secret-power correction when several public linear forms of degree-two ciphertexts must return affine outputs. The restricted linear-width lower bound is rank. One real CKKS workload uses two switches rather than eight relative to per-output lazy relinearization. An optimized factored-lazy evaluator performs the same two switches and produces identical ciphertexts. Generic superiority over that baseline is refuted in the tested construction.

## Semantics and derivation

Two affine inputs under immutable key `s` multiply to
$$
(c_0d_0, c_0d_1+c_1d_0, c_1d_1).
$$
For a vector of such products the quadratic coefficients form `v`. At common modulus and scale, public matrix `W` selects output combinations of the three components. Fix a public factorization `W=A B` of width `r`. Switch the quadratic coefficients of `Bv` to affine correction ciphertexts `u_k` whose phases are `(Bv)_k s²+ε_k`. At output `j` add `∑_k A[j,k] u_k` to the independently formed affine head. The phase is the intended affine term plus `(Wv)_j s²+(Aε)_j`. In a compatible coefficient norm, bound each error by `∑_k ‖A[j,k]‖ ‖ε_k‖`. Corrections shared across outputs can be correlated. For example, a repeated correction with `A=[1,1]` doubles its error. Independent error savings cannot be assumed.

The Lean proofs are `multiply_phase`, `recompose_phase` and `width_lower_bound`. The lower bound applies to fixed linear encodings of all `v` over a field. If the intended operation is required only on a strict reachable set, or if correctness is observed only after multiplication by a vanishing or nonunit secret square, this rank argument need not apply. [Frozen claim](../batches/003-correction-basis.md) · [Lean](../../Mollu/CorrectionBasis.lean)

## Cryptographic interpretation

Use ordinary CKKS parameters, key generation, encoding and relinearization. In the experiment all variants share the evaluation key, degree-two encrypted inputs, output scale, level and contract. Correction-only evaluation wraps Lattigo's gadget product to return the affine switch of a quadratic component. The resulting operation uses public postprocessing of the same transcript and needs the CKKS game's existing joint exposure of the same-key relinearization material for `s²`. For a challenge under that key, the experiment supplies neither a new reduction nor protection in an approximate decryption game. This is a primitive in a leveled evaluator.

## Costs and alternatives

Computing `Bv`, switching `r` vectors and recomposing them costs `r` gadget products plus the additions and public weights of the two maps. Per-output lazy switching needs `m` switches for `m` output forms. If affine heads are also public forms of the same product vector, factoring all components before the switch gives the same rank and can share the affine work. The implemented correction-only schedule does exactly that, with explicit head preparation charged in the timer. On the rank-two fixture with 12 products and eight outputs, all paths match the declared level and scale and meet the decoded complex target. The last two paths are bit-for-bit equal after rescale. Across five CPU samples per path the medians were 21.72 ms, 7.81 ms and 7.78 ms for per-output lazy, factored-lazy and correction-only respectively. The latter two timing ranges overlap. Timing covers combination, switching and rescale of precomputed products. It excludes key generation and product multiplication. [Executable comparison](../../experiments/ckks/correction_basis_test.go) · [Raw CPU record](../../benchmarks/batch-002-003-local.txt)

Prior work on lazy relinearization and joint relinearization with rotation already makes relinearization placement and cross-operation fusion live baselines. GL trace factoring changes the secret powers and ring interface, so the count comparison here does not transfer as-is. [Chen](https://arxiv.org/abs/1711.06319) · [Joint relin/rotation, §VI](https://arxiv.org/abs/2606.25349) · [Trace-Factored BigSwitch](https://opencryptology.org/2026/2058)

## Decision

Independent review found no improvement over optimized factored-lazy under this common-head interface. A potential follow-up needs affine heads with a different scheduling opportunity, for example already available after a typed projection, and must charge all head preparation and output conversion. The proved width bound and encrypted comparison are preserved. [Review](../reviews/batch-002-006.md)
