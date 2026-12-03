# Batch 168 · Shared explicit P47 powers

Frozen 2026-12-03 KST at `ef19cce7f40ac4cd5fedaea187afb5d529f0e8c7`
before coefficient encoding and encrypted execution. The hypothesis is
that an explicit circuit can remove all five avoidable ciphertext
products in the B167 split while retaining its short Q prefix. Keep
the original B154 public projections, disjoint warmup, 32 occupied
query pairs, 2,048 released real coordinates, and the `5e-4` component
error condition. Both the composed incumbent and the proposed arm
terminate at Q0 and scale `2^34`. There is no subsequent RMS evaluation
in this comparison.

The weighted arm encrypts Q/K independently at Q7 and the two values
at Q2. It forms the original gap at Q6 and value difference D at Q2.
For each original odd P47 Chebyshev row use the exact factorization
`P47 = L31 + T32 H15`, then write `L31 = Llo15 + T16 Lhi15`.
Factor each of H15, Llo15 and Lhi15 into a low and high degree-seven
baby with giant T8. For a pivot n of 8, 16 or 32, `T_n T_j =
(T_(n+j) + T_(n-j))/2` gives the realized coefficient transforms.
All six babies use the same T1, T3, T5 and T7. The powers T2, T4, T8
and T16 also share that basis. Generate each power once.

Fix K = 64. Choose the Q6 gap scale so four consecutive squarings and
rescales produce the T16 scale S = q2/K² on Q2. Multiply a copy of
T16 by exact integer K and multiply that copy's scale tag by K. This
preserves its decoded value. Square, double, subtract one, and rescale
at Q2 to produce T32 on Q1 at the same scale S. The main T16 remains
unaltered. Both Lhi15 and H15 can share a schedule with output scale
`s*q1*q2/(s_D*S)` at Q2.

For each T8 merge set the accumulator scale to its target times q3.
Evaluate its left baby directly at the accumulator scale. Evaluate its
right baby at the accumulator scale divided by actual T8 scale. Both
babies are encoded at Q3. Multiply the right baby by T8, add the left
baby at the common accumulator scale and rescale once to Q2. Write
the analogous T16 merge at Q2. The Q1 weighted accumulator and shared
relinearization follow B167. The schedule models sixteen ciphertext
products including the dot, twenty-four public coefficient products,
one integer scale lift, and six rotations. Record actual operations.

Before encryption, apply the actual CKKS public coefficient encoder
at the chosen multiplier scales. Compare the exact-row clear P47 and
the coefficient-encoded schedule over the frozen warmup and occupied
features. Any nonfinite value or codec-only deviation above `5e-5`
from the exact-row output rejects this fixed scale profile. This
spends less than one quarter of the original fixture's approximate
margin to the application gate. The check omits encryption and
runtime rounding noise. For the encrypted pilot apply the original
gap, metadata and feature gates, and inspect the branch errors. A
failed modulus boundary or feature error supersedes the timing plan.

For a successful pilot, compare one fresh complete composed arm
with one explicit arm in each of four blocks, alternating order.
Share each block's dense secret, projected fixtures and the realized
Q0 rotation keys. The cap change requires separate high-prefix keys
and fresh ciphertexts at each arm's issued scales. Record preparation,
raw online process CPU and wall, allocations, actual wire bytes and
the declared operation trace. Only run the paired campaign under a
cooperating exclusive window. The driver does not bind an observer
and its latency evidence remains diagnostic. This experiment neither
normalizes joint security nor measures deployment peak memory.
[B167 baseline](167-weighted-value.md)
