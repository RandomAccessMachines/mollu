# B323 frozen target · Two-coordinate common-gain obstruction

Freeze December 4, 2026 KST from `5e7f67954a5c2a10752ecfe67f96fa7c2c1d2b38`.
Use the held Stories260K query `[309,489]` and its features 19 and 53.
Model output on the original residual by `g*b_f`, where `g` is any
real common gain and `b_f = γ_f X_f / 2^22` is fixed. In coordinates
19 and 53 the independent public replay gives the exact coefficients

- `A = 109906441267 / 8796093022208`
- `B = −202516489287 / 35184372088832`

The fitted prepared target coordinates have the following explicitly
assumed closed real enclosures.

- `53909956851 / 10^12 ≤ tA ≤ 53909956852 / 10^12`
- `−24044130442 / 10^12 ≤ tB ≤ −24044130441 / 10^12`

Prove for every real `g`, `tA` and `tB` in this scope that
`|A*g−tA| ≤ 1/2000` and `|B*g−tB| ≤ 1/2000` cannot both hold. Keep
both inclusive intervals and the inclusive error gate. Give a
nonvacuity check for the target intervals and inspect transitive axioms.

The Lean witness covers exact separation under these hypotheses.
Binding the coefficients and intervals to the fitted checkpoint uses
the independent public replay of the prepared residual and B170's
polynomial. Actual encrypted error, feature-wise output corrections,
and alternative representations have separate contracts. Place the
witness in `experiments/ReferenceStoriesRmsScalar.lean`, outside the
accepted library, with no changes to registered theorem interfaces.
