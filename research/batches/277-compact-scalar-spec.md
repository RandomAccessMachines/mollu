# Batch 277 · Compact-P scalar isolation

Frozen on 2026-12-04 against 56f96d2. Keep the N16384 Q0/Q1
prefix 36028797017456641, 9007199253921793. Append the fourteen
least primes congruent to 1 modulo 32768. Take the largest
single such P at most 522451131083. Reserve Q15 for a future
CtS; feed a fresh encrypted scalar vector at Q14 in this test.
The only evaluation key is ordinary dense-secret relinearization at
Q14/P0. Use the backend's default error and secret distributions.

Fix the CKKS default and mod1 scale to 2^23 for this narrow-Q search.
Encode (I+a·e)/18 at this same scale using B272's exact a. Use
Lattigo v6.2.0 EvaluateAndScaleNew with scale factor one, the B268
(64,3,7) exact dyadic cosine, three double angles, and no arcsine.
Apply the archived B272 degree-15 monomial polynomial with its exact
F40 coefficients, requesting output scale 2^23. The expected
intermediate is Q5 at scale 2^23 and the expected output is Q1.
These scale and level expectations require actual backend checks.

Test the Cartesian product I in {-16,-3,0,3,16} and
e in {-1,-249/256,0,1}. Gate finite complex output error at
5e-4 against 8/sqrt(9+7e) on these twenty points. Record the
intermediate sine residual, final values, and API/metadata failures
separately. Preserve one fresh key draw only. Inputs and expected
values are public and encoded, so this test cannot certify CtS,
carry lifetimes, retained-residual multiplication, or joint security.
Expectations use the ordinary parameter-table size as a screen.
No timing or new bootstrapping key bank.
