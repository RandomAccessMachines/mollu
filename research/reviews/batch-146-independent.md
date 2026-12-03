# Review of the raw-address obstruction

The independent statement review checked the
specialization from packed public linear maps and
pointwise products to one univariate field circuit.
Rotation permutes slot expressions and public linear
maps combine them without adding multiplicative depth.
The off-row set is `{111} ∪ {128,…,402}`. All 276
addresses are distinct modulo the declared prime, with
nonzero witness 112. Trial division through 9,788
independently verifies primality. The occupied B132
packet has 81 distinct addresses and does not by
itself impose the interval hypothesis.

The final Lean source matches the three frozen interfaces.
The source reviewer checked the induction, root set,
injectivity after casting and nonzero witness without
running a separate Lean build. The result records a lower
bound and makes no claim about the cost or existence of
an implementation at that depth.

The exact B132 counterexample for `DH/256` was also
reproduced independently. In the first warmup head and
feature, `D=−231`, `H=−2`, integer nearest-even gives 2,
and field multiplication by `256⁻¹` gives 18,713,602.
The reviewer also rederived the 15,520 changed head
products, 2,049 changed features, and the synthetic
boundary numerators `−1024` and `+1024` at `G=0`.
The result rejects that replacement under the existing
rounded integer contract. Approximate selectors, nonlinear
ingress bases and direct final-output evaluation remain
distinct research options.
[Theorem and counterexamples](../batches/146-raw-selector-depth.md) ·
[Finite artifact](../../benchmarks/batch-146-raw-selector-obstruction.json)
