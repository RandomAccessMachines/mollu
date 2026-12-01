# Limits of exact linear secret actions

## Abstract and candidate

FHE-006 studies two proposed routes to compact exact multiplication. A decoder that is linear in a fixed ciphertext space and separates finite keys needs at least one ciphertext dimension per key when it is closed under exact pointwise product. A two-sided sandwich decoder with normalized secret actions forces a purported public multiplication seam to reveal the actions. Both are restrictions on specific mathematical models.

## Whole-space exact closure

Let `C` be a finite-dimensional vector space over a field `F`. For a finite family of keys `K`, the phase map is `ev : C →ₗ[F] (K → F)`. Its values are the candidate plaintext scalars at each key. Consider a fixed-size public product with `ev(Mul(c,d))(k) = ev(c)(k) ev(d)(k)` for all ciphertexts and keys. A public constant-one representative and separation of each pair of keys imply that the image is all functions on `K`.

For a fixed key `x`, choose an image element `f_y` distinguishing `x` from each `y ≠ x`. The product of the normalized factors `(f_y − f_y(y))/(f_y(x) − f_y(y))` is the indicator of `x`. These indicators span the image. Rank-nullity therefore gives `dim(C) ≥ |K|`. Degree-zero constants and every coordinate function can be instantiated on a nonempty finite key set. Interpolation is a standard mathematical tool, and novelty is unresolved for this application of it. The formal targets are `eval_surjective` and `card_le_dimension`. [Frozen statement](../batches/002-foundations.md) · [Lean proof](../../Mollu/FeatureClosure.lean)

For illustration, evaluation of linear polynomials at any three distinct field elements separates these keys and contains one. The product of two copies of the variable is outside the two-dimensional image. The use of the entire ciphertext space and exact multiplication is substantive. Approximate eigenvectors in GSW, key-dependent switches, special ciphertext domains and secret-dependent decoding corrections have other correctness interfaces. [GSW](https://eprint.iacr.org/2013/340)

## Two-sided sandwich

A second hypothesis uses rectangular ciphertext matrices `C` over a unital semiring and a phase `L C R`. Sampled secret row `L` and column `R` have one fixed unit coordinate each. The attempted public gate is `C J D` with one common seam `J`. Fixing the outer two coordinates at the unit anchors and varying the inner coordinates with public matrix units yields `J[i,j]=R[i] L[j]`. Restricting to the anchored row and column recovers both secret actions directly. Over `ZMod 31`, `L=[1,3]`, `R=[1,4]ᵀ` and the identity seam give a product probe of `1` where the required phase is `12`. Matrix units are valid inputs under the original frozen claim. [Lean theorem and executable example](../../Mollu/FeatureClosure.lean) · [Exact models](../../experiments/foundations.py)

Publishing the required seam publicly breaks the algebraic hiding objective independently of distributions. The result reveals the phase decoder, so any correctness margin that lets the secret party decode the phase applies to a party with the seam as well. A key generation, randomized encryption, compactness or IND-CPA claim for this candidate is unnecessary after this obstruction. No cost comparison to secure encryption follows. The semiring proof works before committing to the room needed for an error distribution.

## Prior art, review and decision

Mali's construction uses superoperators, a distinct secret action and a Module-LWE game. GL encrypts in a commutative multivariate ring and uses trace contraction. Neither adopts the public seam. Earlier work on ciphertext expansion takes explicit scheme and hardness hypotheses different from the exact closure model. [Mali](https://eprint.iacr.org/2025/972) · [Gentry–Lee](https://eprint.iacr.org/2025/1935) · [Ciphertext expansion](https://eprint.iacr.org/2018/583)

Independent review checked the input domains, anchor calculation and conditional interpretation. The two elementary compactness hypotheses are closed in these models. A follow-up must say which ingredient changes, for example noisy gadget-channel actions or a projected typed space with a destination key. [Review](../reviews/batch-002-006.md)
