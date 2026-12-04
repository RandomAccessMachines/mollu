# Independent review · B298 post-fold bypass

I reviewed the local preflight before its integration into B298. The two B295 inputs share the normalized stock T2, T4 and T8 and have distinct unshifted T1 values separated by \(13/2^{24}\). I independently reconstructed the powers by explicit centered quotients with headroom checks at each drop. Any common bounded folded signal cancels in this pair's difference. [Frozen scope](../batches/298-postfold-bypass-spec.md) · [Pinned word collision](../batches/295-power-collision.md)

Exact rational squaring gives a target separation above `0.001207`. The required F40 outputs differ by more than `0.000207` after both tolerances. My independent Bernstein enclosure on 32 equal rational chart segments gives a strictly decreasing F40 and an absolute derivative bound below 20. Consequently the candidate's coefficient on the normalized T1 must exceed \((207/10^6)/(20\cdot13/2^{24})>13\). The carry-16, energy-zero range witness gives a constant coefficient upper bound of about `1.8457031112`. [Batch analysis](../batches/298-postfold-bypass.md)

I verified the sides of the four dyadic witnesses by squaring positive quantities against \(64/(9+7e)\). Each constraint uses \(sz\leq sy\) and the allowed range of the shared folded term to infer \(s\,t\,x^\mathsf T\beta\leq1+s y\). A separate Cramer determinant calculation on the four signed feature rows gives positive weights approximately `7.65960160`, `0.81907671`, `0.33956802` and `0.06561425`. Their exact column combination equals the collision feature vector. Their exact right-side combination gives the declared upper bound below `13/4`, displayed as `3.2487698546`. The upper bound concerns that collision coefficient. [Archived rows and weights](../../benchmarks/batch-298-postfold-bypass.json)

The integrated verifier passed with site packages disabled on Python 3.12.12 and macOS arm64. Its certificate SHA-256 is `826d4c88e5eabb62a26ab8899dfbc89c42a31c944643bb7682187f19be666a13`. The result is conditional on the unshifted T1, the bounded common fold, the four features and the exact real F40 suffix. A shifted T1 can change the allowed common term. No encrypted circuit, changed output chart, key exposure, operation cost or timing was evaluated here.

```sh
python3.12 -B -S -m experiments.stories_b298_postfold_bypass --verify
```
