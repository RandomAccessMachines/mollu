# Batch 289 · Two even cosine factors at a shared power basis

Frozen on 2026-12-04 KST against 9286b7b before native code.
Pin the exploratory candidate SHA-256
b23bd0cd7d20cc3b9a6822dfaed97df6c0c9d4b1dc42aa907e3c0ec081392a62.
The integer coefficients divided by 2^60 are degree seven
in T2(x), so each factor is degree 14 in x. Verify exact
Chebyshev recomposition with an l1 error bound below
7.45e-14 over the real unit interval. Preserve the archived
degree-28 cosine, B282 inputs, 20 public points and B284
ordered Q/P basis, Q13 input at F = 2^24 and inverse target
2^33. Pin the original B268 and B272 coefficient arrays
using the B282 loader. Keep the common stock offset and
three double angles unchanged.

Compare both cosine implementations on the same encoded
zero-mask initial ciphertext and the same realized capped
Q13/P0 seeded relinearization key. For the candidate, retain
the common stock Chebyshev power basis with T8 and lower
powers, then evaluate the two even degree-14 factors
using the stock polynomial evaluator at Q9. Request left
scale 2^19 and right scale T·q9/2^19, where T is stock cosine
target scale. Multiply and relinearize at Q9, then rescale
by q9 to Q8 at T. Require the actual recorded scales to
agree with the target to at least 100 bits of relative
precision. Retain the common angle and inverse schedule.
The strong control uses the original stock polynomial
and its trace must match native EvalMod bit for bit.

Record each factor's local and nominal error, the cosine
discrepancy from the original stock cosine on actual shifted
input, the product error from the actual factor readouts,
and each angle and inverse error plus the original maximum
5e-4 complex output gate. Check zero-mask invariance, degree,
NTT, slot and level metadata throughout. Issue one shared
key bank. Run one fresh encryption on the same key and inputs
only if the transparent candidate passes, then use its same
ciphertext for both arms. Preserve failures. No timed result,
fresh key draw after failure, other factor normalization,
CtS, ring transfer or full refresh bank.
[Factor manifest](../../benchmarks/batch-289-factor-candidate.json) ·
[B285 stock trace](285-scalar-trace.md)
