# Batch 198 · A smaller signed table with cubic correction

The cubic correction admits 16,384 cells under the
same B196 rounding-only tail and the original clear
gain and feature gates. The occupied antipodes can
share one signed F20 table because their gains are
already near the opposite saturation values. The
stock key schedule exceeds B168 before the coarse
return. This batch closes that deployment and retains
the smaller clear table as a future input to a cheaper
residual or return. [Frozen protocol](198-saturated-cubic-spec.md) ·
[Exact table and bounds](../../benchmarks/batch-198-saturated-cubic-gain.json)

## Saturated table and error composition

Use the same three B178 timed masks, fresh coefficient
coins and the 63-cell B196 bound. On the 16,384 grid,
the guard contains 4,378 occupied coarse cells and
53 occupied antipodal pairs. In every such pair, the
original coordinates have opposite signs and both
magnitudes are at least 879/64. Set the table's two
signed outputs to the corresponding $1/2$ and $-1/2$.
The positive exponential series verifies
$\exp(13.7)>799999$, so saturation error is below
$1/800000$. At single occupied cells the F20 code is
nearest to the midpoint of the rational target
enclosure. The canonical half table determines its
antipode by sign. The full occupied check gives the
outward table error $1.084517\times10^{-6}$.
[B196 phase budget](196-shared-stochastic-mask.md)

With $y=g(x_0)$ and $p=1/4-y^2$, the derivative
coefficients for the centered sigmoid are $p$, $-yp$
and $p(y^2-1/12)$. The fourth derivative is
$4yp(1-6y^2)$. On $|y|\le1/2$, the last
factor has magnitude at most one and the first
factor's magnitude is at most $1/(3\sqrt3)<1/5$.
Taylor's theorem gives a remainder at most
$|\delta|^4/120$. On the same interval, derivative
with respect to the coarse gain bounds the correction's
amplification by $1+|\delta|+\delta^2/2+|\delta|^3/3$.
The ideal and F20 coarse inputs stay in the interval.
The $1/4$ sigmoid derivative bound carries the
earlier B192 error. The resulting clear gain budget
includes $1/800000$ through the polynomial separately
from the Taylor remainder and upstream phase error.
[Derivative compensation](https://eprint.iacr.org/2026/1533)

| Grid | Occupied pairs | Clear gain bound | Clear feature bound | Admission |
| --- | ---: | ---: | ---: | --- |
| 8,192 | 89 | $5.408061\times10^{-4}$ | $1.625876\times10^{-3}$ | Sufficient screen fails |
| 16,384 | 53 | $8.165221\times10^{-5}$ | $3.811388\times10^{-4}$ | Pass |

The 8,192-cell control also misses the prescribed
saturation domain. Its result leaves other approximations
open. At 16,384 cells the gain bound leaves approximately
$8.35\times10^{-6}$ in gain-output units for the protected
arithmetic and return. The probability piece concerns
only B196 rounding conditional on the upstream phase
guard. The deterministic enclosure covers the frozen
guarded fixture and table. It neither bounds new encrypted
operations nor certifies additional packets.

## Extra residual level

Use the B192 late value fold and carry $y$ and $V$
at Q4. After sharing the square of $y$, the cubic
coefficient times $V$ is available at Q1 in the level
model. Produce $\delta^2$ at Q2 and $\delta^3$ at Q1
from a Q3 residue. Their weighted products can reach
Q0 with the other Taylor terms. This counts levels
and grants compatible scales. The same bank geometry
charges 3,145,728 B more for selector limbs and
1,048,576 B more for the residue-folding key. The
67,569,432 B subtotal already exceeds B168's complete
64,493,158 B. Including one modeled Q4 return raises it
to 71,501,592 B. The modeled extended loop drops to
2,789,376 interior external products on the timed roster.
The revised coarse scheme needs a paid packing and return
and a cheaper residue transport before a native campaign.
[B192 cost model](192-smooth-affine-gain.md) ·
[B168 incumbent](168-shared-weighted.md)

```sh
python3 -B -m experiments.saturated_cubic_gain |
  diff - benchmarks/batch-198-saturated-cubic-gain.json
```
