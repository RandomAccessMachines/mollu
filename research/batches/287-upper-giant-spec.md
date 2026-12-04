# Batch 287 · Bound the largest affordable upper-giant rescale scale

Frozen 2026-12-04 KST after a floating-point linear scout and
before the exact certificate and Lean proof. Keep B286's stock
degree-28 Chebyshev schedule, three double angles, degree-15
inverse, fixed B281 q0/q1/P0, inverse scale at most 2³³,
ordinary size screen QP ≤ 2⁴³⁰, and B281's public F·q14 floor.
Allow any distinct N16384 splitting scalar primes and changing
q14 under that floor. Study all input scales F ≥ 2²⁴.

Write f = log₂ F, z for the inverse output log scale and xj
for log₂ qj. The upper-giant scale immediately after its Q10
drop is T·q9/S16. The target Lean theorem takes real log
coordinates and the following explicit premises:

- f ≥ 24 and z ≤ 33.
- The sum of x2 through x13 is ≤ 430 − 774143/4096 + f − 20.
- The first inverse guard gives 15f ≤ x2+2x3+4x4+8x5+z.
- For index sets (6), (6,7), (6,7,8), (2,6,7,8,9,10),
  (2,3,6,7,8,9,10,11), (2,3,4,6,7,8,9,10,11,12),
  the corresponding log sums are bounded below by
  65536, 136486, 214668, 459953, 628491 and 802772 divided by 4096.

Under these premises prove the exact upper bound

```text
−127f/8 + (x6+2x7+4x8)/8 + x9+x10+2x11+4x12+8x13
≤ 101059/8192 − (183/8)(f−24), and in particular < 13.
```

An executable checker must derive the first inverse guard
from the archived B284 evaluator rows, verify directed log
floors from exact prime and product integers, and check the
nonnegative weighted certificate. The statement relates
stock scale geometry only. A failure of any model premise or
an exact bound reaching 13 refutes the frozen target. The
point 2¹³ concerns scale headroom and does not define an
accuracy necessity or establish a lower bound on error.
