# Batch 282 · Fresh encrypted scalar on the B281 high basis

Frozen on 2026-12-04 KST against a3b5f51. At N16384 take the
exact B281 high Q/P geometry reported by the exact replay.
Reserve Q14 for a possible later CtS, start this test at Q13,
and fix the default, input and target F = 2^20. Issue one
dense seeded singleton relinearization key capped at Q13/P0,
serialize and reload it. Use the backend's default sampler laws.

Use the exact B268 profile-47 cosine coefficients through degree
28 without refitting, the original K=18, stock 1/4 shift and
three double angles, no arcsine stage, then the B272 degree-15
F40 power polynomial. Use the B281 exact chart amplitude
a' = 2*(7*(2^51*741451/q2)^2*2^19/q1)/17179672577.
Encode (I+a'·e)/18 at F and check the actual plaintext and
fresh symmetric ciphertext decoding at Q13. Compare the
stock sine after double angles at Q5 and the final F40 stage at
Q1 with their exact target scales. Score the requested 20 public
points I in {-16,-3,0,3,16}, e in {-1,-249/256,0,1}. Require
finite complex errors and a maximum final absolute complex
error of 5e-4 against 8/sqrt(9+7e).

Record a clear application of the frozen coefficients to the
actual encoded and encrypted input coordinates to distinguish
input rounding or fresh encryption error from subsequent
polynomial arithmetic error. The clear diagnostic evaluates
the same rational coefficients using the declared numerical
arithmetic. It does not create a new uniform bound.
If the fresh path misses the accuracy gate with valid metadata
and no execution error, also evaluate the same encoded plaintext
as the body of a transparent degree-one ciphertext with an
exact zero mask. Use the same evaluator and key, and charge
no new key. That one control can expose deterministic encoding
and CKKS integer-rounding effects; it is no cryptographic
accuracy or security evidence.

Use one fresh draw only. No retuning, actual producer chart
lineage, ring transfer, CtS, or full refresh bank. Record
setup and API failures separately from successful numerical
rejections. Use one cooperative verification CPU, no timing.
[B281 upstream producer and priced basis](281-wide-energy.md) ·
[B277 native scale rejection](277-compact-scalar.md)
