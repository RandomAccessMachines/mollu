# Frozen B284 prime and linear scale scout

Frozen 2026-12-04 KST before evaluating candidate prime chains. Use B283
source `728b779` and the exact B281 q0, q1 and P0. Keep the degree-28
cosine, three double angles and B272 degree-15 monomial inverse. Fix
input `F=2^24` and requested inverse output `O=2^33`, the largest
permitted output scale for the unchanged B281/B283 residual product.

Use one CtS-only q14 prime. Pick the least prime congruent to one
modulo 32768 with `2^24·q14 ≥ 2^20·562949952798721`. At fixed q0 this
preserves the ideal product of the stock CtS gain and encoding scale.
The exact determinant of the existing sparse layout and its rounding
are separate native gates. Include q14 and P0 in the exact `QP≤2^430`
screen, and ensure every used prime is distinct and below `2^61`.

Freeze the following four candidate orders. Assign the ten least
distinct N16384 splitting primes to `(q6,q7,q8,q9,q2,q10,q11,q3,q12,q4)`
in this order, which follows decreasing positive B283 dual weights.
Check that order and its single swaps `(q11,q3)`, `(q4,q12)` and `(q2,q9)`.
In each row derive the minimum integer `q13` and `q5` that makes their
dependent guards strictly less than one using the B283 eighth-power
monomials. Because all those exponents at these two positions are
negative, find the minimum with exact binary search, then choose the
first unused NTT prime at or above it. Complete the check against the
unmodified exact giant ordering replay. Stop after these four rows.
Prime searches visit at most 1,024 splitting progressions per derived
coordinate. Report every row including failures. If two or more pass,
choose the least exact QP product. Choose no weaker gain, endpoint,
accuracy or security interpretation as part of the scout.

The outcome concerns scale guards and a public coefficient-scale proxy.
Native frequency coefficient encoding, actual scalar and complex
accuracy, complete cost and joint security remain separate. Use no
ciphertexts, keys, external compute or timed evaluations.
