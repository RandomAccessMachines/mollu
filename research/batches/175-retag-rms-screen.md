# Batch 175 · Cheap retag and inverse-free screen

Frozen 2026-12-03 KST from `e7bd156289f4cebb250a3b7c2c20f0dcda798c72`
after B172's native output and guard failure. This is a finite
parameter screen. The native worker requires separate admission.
Keep B172's q0, P0, six residual primes, complex layout, fixtures
and fitted values. Change only the public refresh adapter and its
working parameters. At level zero copy the input and change its
scale tag from `2^34` to `2^28`, with identical coefficient residues.
Use R=256, EvalMod scale `F=2^43`, message modulus reference
`q-hat=2^36`, sparse weight 32, CosDiscrete K=18, nominal degree 48,
two double angles, and no inverse polynomial. Use three CtS factors
at 42-bit primes and three StC factors at 35-bit primes.

ScaleDown multiplier is one because `round(q0/(R*2^28))=1`.
ModUp multiplier `F/(R*2^28)=128` is exact, so the stock CtS
normalizes the phase by the true q0. Apply 1/64 in StC so the old
unit is restored. Its linear response is
`(R/64)*QDiff*(coefficient/q0)=coefficient/2^34`.
The pure retag does not change the normalized principal radius.
Lattigo's CosDiscrete setup chooses interpolation width
`1/MessageRatio`, which here narrows from 1/8 to 1/256.

Encode the fixed warmup and occupied packet with native Q0 encoding.
For those finite vectors, report the exact signed phase radius and
the conditional contribution to that radius from (5e-4) all-slot
incoming error. Compare with 1/256. This bound follows from the sum of
normalized Fourier coefficients having unit absolute weights after
normalizing by the number of slots. Keep encode rounding and future
bridge error visible. There is no uniform domain claim over all possible
Stories token mixtures.

Evaluate the actual native polynomial and both double angles at each
phase coefficient and each integer carry from −17 to 17. Repeat at both
endpoints of the small conditional coefficient perturbation for
diagnosis. The sum of local maximum errors times four is a conservative
sampled numerical scale-to-slot estimate under independently varying
carries. Pass the cheap screen only with radius below 1/256, both
cohorts' maximum resulting estimate at most 5e-4, and a smaller
coefficient bank than the B172 frozen candidate. Do not substitute a
different degree, scale, support or floor after seeing this screen.
The finite endpoint check leaves interior approximation, the actual
CKKS arithmetic, bridge tail and related-key exposure open.

Any native follow-up needs a separately approved host window and a
budget no larger than B172's native threshold. Keep B172's added
complex, guard, model and level gates. Distinguish the decoded CtS
reference, the exact exported polynomial on those inputs, the FFT of
actual EvalMod output and native StC. This isolates a native output
failure better than another stage-radius observation alone.
[B172 failure](172-rms-refresh-continuation.md) ·
[Pinned Lattigo setup](https://github.com/tuneinsight/lattigo/blob/v6.2.0/circuits/ckks/mod1/mod1_parameters.go)
