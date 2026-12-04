# B330 native scale-invariant tensor probe

Frozen 2026-12-04 KST at bc37ba8. This is an untimed BGV correctness probe of the B328 combined owner factor and the explicitly revised B327 F24 release. It does not preserve the historical F22 word contract.

Use N8192, T=8899605430273, ordered Q=[17592185438209,144115188075134977], P=[65537] in Lattigo v6.2.0. Use B219's pinned 32-by-64 fixture, U=(F11,F13), V=(F4,F13), and shared F13 differences. Issue U, V and B=U−64V as quantized gain/offset factors, never evaluated residuals. Hold the ciphertext input level at Q level 1. Two fresh draws use stock IID ternary and default discrete Gaussian noise, symmetric encryption, a common secret and realized relinearization/Galois keys within each draw. Use one higher-prefix key for each distinct operation including the six direct feature rotations. This diagnostic bank is not a minimal deployment forecast.

Compare the following exact same gain and difference ciphertexts through:
- Ordinary first tensor and ordinary cross tensor.
- Scale-invariant first tensor and ordinary cross tensor.
- Scale-invariant first tensor and scale-invariant cross tensor.

Call stock MulNew and MulScaleInvariantNew explicitly. Both use scale product, with the invariant path multiplying it by the inverse of negative Q modulo T. Sum the two degree-two head tensors before relinearization. Offset ciphertexts are freshly issued at the corresponding first-product scale, shared between the two invariant paths and distinct from the ordinary offset. Both scales decode the same offset words. Apply panel (2048) and row permutations, then add the offset. The U branch is the revised release. Cross multiply evaluated V and B at their actual scales. On the degree-one cross result check both standard Rescale to Q0 before feature folds and feature folds at Q1 followed by standard Rescale. Use the non-invariant evaluator instance for explicit Rescale so it is a real drop, with output scale multiplied by Q1-prime inverse modulo T.

At every input, first tensor, relin, head fold, offset addition, high cross tensor, low drop and each later fold compare decrypted lane values against an independently computed signed-integer or prime-field reference. Record degree, level, scale, root count, coefficient phase mismatches, first wrong lane and first failed stage per path. Check all 8192 lanes. Record exact Q, P and realized RingQMul extension primes. Record numerical differences rather than stopping at the first mismatch, while rejecting metadata or API errors. The two fixed draws are a diagnostic sample with no wider-basis retry or timing. A path passes only if both draws agree at every stage through the final F40 word. Other claims require their own controls.
