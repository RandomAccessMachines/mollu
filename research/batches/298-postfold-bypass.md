# Batch 298 · The bounded post-fold one-product correction fails

The B295 collision requires a coefficient above 13 when the
correction multiplies the original encoded T1 in normalized units.
Four signed range constraints bound that same coefficient below
13/4 for an affine combination of the stock T2, T4 and T8. This
rules out that single product even when its common folded input
can be any deterministic function of the stored T2 with values
in \([-1,1]\). [Frozen model](298-postfold-bypass-spec.md) ·
[Exact receipt](../../benchmarks/batch-298-postfold-bypass.json) ·
[Independent review](../reviews/batch-298-independent.md)

## What binds the coefficient

Let \(z=g(w)+tB(w)\), with t the unshifted encoded T1 word divided
by \(2^{24}\) and w the signed stored T2. Keep the fixed chart for z
and apply the exact F40 inverse. The B295 pair shares w and all
three stock normalized powers, while its T1 words differ by 13.
Both accuracy requirements force the left decoded output above the
right. The directed F40 derivative enclosure gives a strictly
decreasing map, so \(B(w)>0\). Its absolute derivative bound L
forces \(B(w)\ge (g_{\rm gap}-2/2000)/(L\cdot13/2^{24})\), using the
directed lower target gap \(g_{\rm gap}\). A constant B separately
hits the allowed range at carry 16 and energy zero.

For the one-product candidate write \(B(w)=x^\mathsf T\beta\),
where \(x=(1,T_2,T_4,T_8)\) contains the normalized stock powers.
Each certified outward sine boundary y and side s constrain
\(sz\le sy\). The folded range implies
\(s\,t\,x^\mathsf T\beta\le1+s y\). The exact positive combination
of four rows equals the collision feature vector. Applying the
same weights to their right sides gives the upper bound.

| Quantity | Display value |
|---|---:|
| Necessary lower bound at the B295 collision | 13.3960772570 |
| Global constant upper bound at carry 16 | 1.8457031112 |
| Affine stock-power coefficient upper bound at the collision | 3.2487698546 |

## Evidence and decision

The approximate preflight supplied candidate rows from the 99
public probes. The archived verifier uses only the four fixed
rows. It replays the paid chart from its pinned receipts, checks
centered headroom before and after the original prime drops, and
verifies the direction of every outward boundary. It recomputes
the entire F40 derivative enclosure over 1,024 chart segments
and solves the weight system over the rationals. All decisions
use exact fractions and directed enclosures. The result is a
finite obstruction in the predeclared real model. It does not
depend on the approximate optimization or on a particular choice
of g within the allowed range. [Verifier](../../experiments/stories_b298_postfold_bypass.py)

This closes the constant and affine stock-power corrections with
this unshifted T1 feature. The result extends the bounded analysis
of B297 beyond its fixed pre-angle branches. It uses the same exact
linear-inequality technique and claims no new primitive. A distinct
feature, a shift of T1, additional products, or a different range
for the common fold requires its own test. No key was issued, and
encrypted precision, related-key security and performance are open.
[B297 scope](297-cubic-dual.md)

The focused replay passed on macOS arm64 with Python 3.12.12. The
`-S` run uses the standard library and the repository's exact code.

```sh
python3.12 -B -S -m experiments.stories_b298_postfold_bypass --verify
```
