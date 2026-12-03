# Batch 198 · Saturated antipodes and cubic gain

Freeze 2026-12-04 KST from `f9ea97e`. Keep the B196
63-cell rounding envelope, the B192 input phase guard,
and the physical gain and F13 feature gates. Screen
8,192 and 16,384 coarse cells. Keep the three original
timed masks and the separate planned eight-lane warmup.

Enclose the signed occupied coarse coordinates of all
264 phases. Require every occupied antipodal pair to
have each signed real coordinate at magnitude at least
13.7. Set the positive member's table value to $1/2$
and the negative member's to $-1/2$. At a singly occupied
cell round the midpoint of a rational sigmoid enclosure
to F20 and set its antipode by negation. Empty pairs have
code zero. Verify each occupied code against an outward
enclosure and freeze a common $1/800000$ absolute
coarse-table error budget. This is an approximate
signed table. The original finite target stays fixed.

For $y=g(x_0)$, $g(x)=\operatorname{sigmoid}(x)-1/2$
and $p=1/4-y^2$, the candidate correction is

$$y+p\delta-yp\delta^2+p(y^2-1/12)\delta^3.$$

Use $|g^{(4)}|\le1/5$ on the real line and the
Lipschitz factor $1+|\delta|+\delta^2/2+|\delta|^3/3$
in $y\in[-1/2,1/2]$ for the implemented clear polynomial.
Account for the B192 upstream gap discrepancy using
the existing $1/4$ derivative bound. Combine the
rounding tail, table approximation, and Taylor truncation
without assuming independent errors across terms.
Record numerical failure of a sufficient screen separately
from an input counterexample.

Price the extra residual level under the B192 late
value-fold model. Keep $y,V$ at Q4. Each value-weighted
cubic coefficient can reach Q1. Compute $\delta^2,\delta^3$
from a Q3 residue, meeting the final Q0 output in the
level-count model. Charge the extra selector limbs and
fold key. The unchanged B192 key-shape budget remains
the storage gate. A different bank requires its own paid
layout and conversion. Stop before native tests if the
complete model misses B168. This is a clear numerical
and operation-geometry experiment. It does not measure
encrypted CKKS scales, switch error, memory or speed.
[TFHE derivative compensation](https://eprint.iacr.org/2026/1533) ·
[B192 Taylor control](192-smooth-affine-gain.md) ·
[B196 mask rounding](196-shared-stochastic-mask.md)
