# Batch 196 · Coefficientwise stochastic rounding on shared masks

Freeze 2026-12-04 KST from `d9fdc3b`. Test whether one
public rounded array per original B178 mask can retain the
32,768-cell B195 quadratic contract. Keep the B190 affine word,
B192 phase guard, F13 weighted projection and packet gate of
\(2^{-40}\) for rounding alone. Compare with B195's 14 modeled
views for the timed roster and B192's ordinary nearest-even quantizer.

For integer word \(a=\Delta q+r\), \(0\le r<\Delta\), draw
one independent uniform integer \(u\in[0,\Delta)\) per physical
mask coordinate after the inputs and secret are fixed. Output
\(\Delta(q+1_{u<r})\) and round each body by nearest even.
The implicit zero choice has no mask term. A negative extraction
uses the negative of the rounded word. The corresponding scalar
coin is \(\Delta-1-u\). Prove arithmetic sign compatibility
and the mean-zero error identity for the uniform coin. The
affine difference between original and rounded phases still
supplies the B192 Taylor increment.

At a fixed extracted coefficient, distinct secret support
indices refer to distinct mask coordinates. Verify this for
the B178 block support and the retained positions. Use
the bound of 229 selected terms, Hoeffding with error range
width one cell per term, and half a cell for the body. Test
a 63-cell absolute error envelope, with a rational lower
bound on the tail exponent relative to the logarithmic
union threshold for all 264 fixed phases including warmup.
No independence between lanes is required. The probability
claim conditions on the original phase guard and fresh coins
for the already fixed packet.

Check signed extraction, congruence and residue with exact
fixtures. Evaluate the original gain \(9\times10^{-5}\), feature
\(5\times10^{-4}\), and occupied antipode gates at the 32,768
grid. Also report a 16,384-cell sufficient-bound control.
Stop before a native run unless the storage model fits B168.
The unchanged late-residue selector bank, B192 coarse return,
related-secret exposure and packed PBS work retain their costs.

The arithmetic Lean targets are zero weighted error for the
two rounding outcomes and the exact negative-coin reflection
for every positive integer step. The probability and exact
layout checks remain separate. Randomized modulus switching
and derivative correction are known. Assess only the retained
shared-mask layout and its guarded workload consequences.
[Randomized modulus switching, Lemma 3.1](https://opencryptology.org/2023/910/versions/20230612T074244Z.pdf#page=8) ·
[Derivative correction](https://eprint.iacr.org/2026/1533) ·
[Common-mask construction](https://eprint.iacr.org/2025/2112)
