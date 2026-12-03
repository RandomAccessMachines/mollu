# Batch 172 · Restore levels at the post-RMS boundary

Frozen 2026-12-03 KST from `9d5ab731e92696afce53127517e492f8062ab7f9`
before the scalar screen and native pilot. Use the fitted paired-complex
B170/B171 normalized vectors and the true model output from the
existing fixture. There are 8,192 physical slots at N=16,384.
Only head zero at `lane+256*feature` holds valid values, with real and
imaginary features separated by 32. The first pilot reencrypts the
public fixture at the actual boundary. Its result addresses refresh
feasibility, with chaining from the real B171 ciphertext a separate
execution obligation. Input is degree one, Q0, scale 2^34, and the
previous standard batched representation. Output must preserve that
representation and scale at Q6 with the same feature units.

Use the exact residual moduli
`[87961108481,17179672577,17180262401,17179410433,17180393473,17181442049,17173774337]`
and P0=`4503599627763713`. The first prime is the actual B171 Q0.
The six output primes each approximate 2^34. The last replaces the
B171 RMS square modulus after the refresh boundary. Use explicit
dense IID ternary with nonzero probability 2/3 and stock Gaussian
error; the encapsulation secret has fixed support weight 32 with
random signs. Keep the stock dense-to-sparse and sparse-to-dense
phase operations. Evaluate an N=32,768 parameter and price screen at
the same logical slots and a possibly sparse transform without
actually generating its keys.

Let q-hat = `2^36`, R = 8, Delta = `2^34`, and F = `2^40`.
ScaleDown has multiplier `k=round(q0/(R*Delta))=1`. ModUp uses the
exact integer multiplier `M=F/(R*k*Delta)=8`. For lifted coefficient
`z`, the stock CtS normal coordinate before the polynomial's shift is
`z/(R*k*Delta*(q0/q-hat))=z/(2*q0)`. Multiply the CtS linear map by
exact 2 so the polynomial sees `z/q0`. The native inverse branch
restores the qDiff factor `q0/q-hat`. Multiply the StC linear map
by exact 1/2 to preserve the original feature units. Both factors
are fused into existing transforms. Stock R=256 fails ScaleDown.
An uncorrected ratio-eight path sends an odd carry to a half turn;
test that claim numerically in the public scalar screen.

Use stock CosDiscrete, K=18, nominal polynomial degree 48,
EvalMod scale 40, and one factor at each of three 42-bit CtS
and three 36-bit StC levels. The frozen finite candidates, in
increasing depth order, are two double angles with arcsine degree
3, two with arcsine degree 5, and three with arcsine degree 5.
Encode the exact fitted fixture using the stock encoder at Q0.
Check the actual signed coefficients and the realized backend
polynomial for every wrap from −17 through 17, independently
for every coefficient. Sum the maximum per-coefficient errors
and multiply by R/2 as a conservative decoded absolute error
estimate across independent carries, using binary64 evaluation
for this screen. This estimate is numerical and omits CKKS
rounding and entry errors. Choose the first candidate with
screened bound at most 5e-4 on warmup and packet. If none qualifies,
run no native keys. The selection receives one fresh key draw
and a disjoint warmup and occupied packet.

Count actual native Galois material at its declared sufficient
stage caps and record the complete one-P union. Stage maxima are
valid provisioned caps even when a particular factor executes
lower. Share a key only when its basis, realization and cap
cover every consumer. The B171 upstream key union and this
isolated worker's separately drawn keys have no measured
compatible reuse. Compute a conservative additional-bank
price before issuance. The native run is blocked above 8 GiB
of evaluation key coefficient payload or 24 GiB of declared
host reservation. Track serialized key bytes, preparation,
the required Q0 CopyNew and normal input/output metadata.
Stages and trusted diagnostics use separate boundaries.

For native acceptance check finite slots, maximum added complex
error at most 1e-3, maximum model component error at most 2e-3,
guard magnitude at most 5e-4, and output Q6 at 2^34.
Exercise the six actual output levels with six encrypted
multiplications and rescales by a fixed three-quarters scalar
at each consumed prime's exact scale. This is a continuation
budget check and omits the trained MLP. The run is an isolated
correctness diagnostic. Joint security and peak residency
remain separate.

[B171 boundary](171-shared-rms-pair.md) ·
[Sparse encapsulation](https://eprint.iacr.org/2022/024) ·
[CosDiscrete](https://eprint.iacr.org/2019/688) ·
[Pinned evaluator](https://github.com/tuneinsight/lattigo/blob/v6.2.0/circuits/ckks/bootstrapping/evaluator.go)
