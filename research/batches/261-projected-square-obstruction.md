# Batch 261 · The ambient square strands cannot square a projected phase

Keeping the B260 energy ciphertext in its smaller-ring module preserves linear operations. The corresponding ambient square strands are insufficient for one ordinary square under a universal affine-linearity contract. This rejects reusing just the original `s` and ambient `s²` strands as the complete nonlinear continuation basis. It gives a precise limit on an otherwise inexpensive key-reuse hypothesis. [B260 projection](260-coefficient-projection.md) · [Frozen statement](261-projected-square-obstruction-spec.md) · [Lean source](../../Mollu/ModuleSquareProjection.lean)

Let `S` be a field of odd characteristic or characteristic zero, `R` a commutative `S`-algebra, and `π : R →ₗ[S] S` a projection with `π(1)=1`. Suppose an ambient element `x` has `π(x)=0` and `x²=z` for a nonzero scalar `z`. Fix the candidate's public coefficients and allow an arbitrary constant and arbitrary `S`-linear maps `a,b`. The proposed expression for the projected square is

\[
  (\pi(s))^2 = c+a(s)+b(s^2) \quad\text{for every }s\in R.
\]

The witness `s=0` forces `c=0`. Adding the equations for each sign pair eliminates the linear term. The pair `±1` forces `b(1)=1`, while `±x` forces `b(z)=0`. Linearity instead gives `b(z)=z`. Lean checks this contradiction for the stated field and algebra. The proof includes all affine terms and allows the maps to be any linear maps with the declared public coefficients. Euler or sampler assumptions are unnecessary for this statement.

In `R=S[Y]/(Y^r−Z)` at even `r`, the zero-strand projection and `x=Y^(r/2)` have the required properties. The exact oracle checks the witness in degree eight with rank four. It also reads B260's priced split profile from the B250 receipt and repeats the rank-256 check over its two ordered ciphertext primes, substituting a valid order-128 root for `Z`. The conflicting output values are `Z` and zero in every case. The concrete specialization is an executable arithmetic check. The Lean theorem assumes the projection and square identities.

The conclusion uses a universal ambient-secret contract including the five witnesses. It leaves fixed-support sampler domains, randomized or nonlinear evaluation, other representations, and additional independently keyed quadratic payloads open. The theorem does not rank CPU speed or establish cryptographic security. HERMES ring switching and ordinary relinearization provide separate options with their own cost and exposure. [HERMES §3.2](https://eprint.iacr.org/2023/1244.pdf#page=13) · [BGV](https://eprint.iacr.org/2011/277) · [Independent review](../reviews/batch-261-independent.md)

Reproduce the exact witness with `python3.12 -B -m experiments.projected_square_obstruction`. The scoped Lean proof at the unchanged `aeef8ea` statement passed using Lean 4.29.1 on macOS ARM64. Its targeted axiom check lists only the registered foundational dependencies.
