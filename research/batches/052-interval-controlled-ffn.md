# Batch 052 interval-controlled gated polynomial follow-up

Frozen on 2026-12-03 KST after closing Batch 051 at its fresh
worst-row failure and before scoring or capture of this batch.
Retain the same checkpoint, layer, public input normalization,
three encrypted weight maps, 64 output coordinates, and
5% aggregate / 15% worst-row endpoints. Use every available
Batch 050 and Batch 051 context for development. The four new
held-out contexts in this batch are authored and frozen once.
Report their full cohort and the subset with feature bytes
absent from both development captures.
[Batch 051 specification](051-complex-step-ffn.md)

## Separate model and representation gates

Use the Chebyshev interpolant to the actual even part of
SiLU at first-kind nodes on `t ∈ [-1,1]`, with `g=5t`.
Set its other odd coefficients to zero and place 5/2 at degree
one. Search degrees 6, 8, 10, 12, 14 and 16 in that order.
Select the first polynomial whose scalar error is at most
`0.003` on the 4,097-point uniform mesh and whose whole-block
output passes 3% aggregate and 8% worst row on each previous
cohort separately. The mesh criterion is a finite numerical
screen. No continuous approximation certificate is inferred.

Form the same exported integral and use the largest dyadic
step from Batch 051 that meets its drift budget and the tighter
development gates on every previous cohort. This public step
and the complete coefficient bytes are selected before fresh
capture or scoring. If either candidate misses the unchanged
fresh full-block gates, preserve the failure and stop this
encrypted comparison. Report sampled approximation separately
from encrypted error. Recompute the exact dyadic difference of
the two mathematical polynomial paths on the captured inputs
and weights. The exact per-sample check excludes CKKS noise.

## CPU arms and interpretation

Use width 32 and standard CKKS with `N=16384` if all plans fit.
Keep the ordered Q/P basis fixed in the primary comparison.
All arms produce degree-one level-zero output and return all
64 requested coordinates. Record observed output scale and
whether the client or server extracts the real payload.

Before timing, the first correctness-only trial used `P=1099511922689`
and missed the absolute model-correspondence gate on every arm. One
fixed diagnostic retry changed only P to `4503599627763713`. It
passed all five at the same `5e-4` backend residual limit. Freeze
this P for timing with scale `2^34` and the previously fixed Q order
`[140737488486401, 17179967489, 17179672577, 17180262401, 17180295169,
17180393473, 17179410433, 17180557313]`. Both pilots remain
separate from the latency sample set.

| Arm | Projection and nonlinear evaluation |
| --- | --- |
| A | Hoisted separate W1/W3, library real polynomial, up product |
| B | Fused complex W1/W3 and conjugate split, same library real polynomial |
| C | Fused complex W1/W3 and conjugate split, balanced real quadratic factors with U as a leaf |
| D | Fused complex-step projection and integral, terminal imaginary release |
| E | Same as D, with a late real projection before return |

For C, prepare the real monic quadratic factors of P and absorb
its leading coefficient into W2. Share the raw gate square in
the factor preparation. Validate the reconstructed polynomial
and actual encrypted precision. A polynomial of even degree
d can be factored into real quadratic factors by grouping
nonreal conjugate roots and pairing real roots. The product
tree over those factors and U exposes the same algebraic depth
as evaluation of degree d+1. Frozen measurements charge all
physical rescale calls, factor formation and key requirements.

Use four fresh key blocks and two timed input batches per block,
covering all 256 fresh positions, with one disjoint equally
occupied warmup. Use process/arm order A B E C D, D C E B A,
C D B E A, A E B D C. Each pair has two observations in each
relative order at the block level. Build before timing and use
`GOMAXPROCS=1`, `GOGC=100`. Each arm uses the same source
secret within a block and can issue its own minimally shaped
material. Log exact sampled key setup, actual wire bytes and
prepared operands. Charge client encryption and release,
both codec runs and the complete server path to total time.
Report setup and reuse separately. Do not run competing local
research builds while collecting raw timings.

Require the Batch 051 5% paired median and each-key improvement
against the strongest passing relevant real-output control,
alongside a measured material saving without extra key or
wire bytes, for the scoped implementation-adoption decision.
D is a separate terminal comparison. Its client sees the
complementary component of a public-model function. A common
basis result alone cannot prove uniform deployed security or
equivalent parameters across schemes. Timing without an
eligible reservation remains diagnostic.
