# Batch 213 · Alternative public weights for the shared statistic

Freeze 2026-12-04 KST from B212's original scope
`25cb03a7118a2f64fb31c93c4e2b72fc02d3f1d6`. B212's first solver run
breaches the fixed projection gate even with the new cross-head
terms. Change only the statistic appearing in that same candidate
class. Keep the coefficient cap, denominator positivity, finite
checkpoint contract, training and holdout roster, and at most six
solves per declared statistic.

Use two public alternatives.

- The raw-gap energy is `s=sum_h radius_h²*x_h²/sum_h radius_h²`.
  This treats a logit of the same magnitude identically across heads.
- The fourth-moment statistic is `s=sum_h x_h⁴/8`. This concentrates
  the correction near the largest normalized gaps. Its algebra can
  use the already required `T2,T4` powers, with further encoding and
  scale alignment still owed.

Both statistics stay in `[0,1]` on the same public head box. Neither
uses the held-out gap, secret key, or decoded state to choose a
statistic. Report each outcome independently, including exact
nonnegative dual witnesses where the bounded class is infeasible.
If a fitted arm survives, require its fixed coefficients to pass the
same untouched projection and tracked RMS energy checks before
thinking about a native test. Keep the paid complex feature layout
and B212's full-throughput operation count as the comparison.

[B212 fixed gate](212-shared-projective-spec.md) ·
[B193 prior obstruction](193-weighted-depth-five.md) ·
[B168 complex-panel control](168-shared-weighted.md)
