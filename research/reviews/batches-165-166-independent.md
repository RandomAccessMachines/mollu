# Independent review of the centered lift and projected return

An independent check confirmed exact distinct split primes, the
payload of the low base-2^21 q-only bank, and the source and fixture
hashes. The integer oracle independently convolves centered public
masks and fresh weight-32 secrets. The signed inputs at the two
adjacent odd-modulus midpoint positions are also in the executable
regression. The exact weight-32 lift bound is 16 carry turns. The
high native modulus-down can choose a different representative at
a P midpoint because the backend's approximate basis extender uses
binary64. Its resulting one-count correction is separate from the
integer lift and from sampled CKKS phase error.

The projected return keeps the full degree. It applies W-linear
extraction with interleaving into a Y-subring, before sparse FFT
evaluation. HERMES's module layout and the weighted-trace rule in
field switching are relevant baselines. Constraining both error
and payload to the subring with uniform full-ring masks would create
noiseless equations in the other residues. The actual rows retain
dense error. The sixteen related payloads and the bridge cycle
remain obligations for any security claim.
[Field switching](https://eprint.iacr.org/2012/240) ·
[HERMES](https://eprint.iacr.org/2023/1244) ·
[Sparse-secret encapsulation](https://eprint.iacr.org/2022/024)

The fixed-row cost argument specializes the compact target at a
primitive root `ω` with `ω^8192=1` and exact order 8192. With
`τ=ω^4`, let `S` shift the mask's sixteen coefficient values with
a `τ^-1` wrap. The matrix is `I+A+A²` for `A=ωS`. Thus
`A^16=ω^12 I`. A kernel vector is fixed by `A^3`, so `A` acts on
that vector as `ω^12` and forces `ω^36=1` unless the vector vanishes.
The Lean lemma isolates the last implication. An exact finite
oracle confirms rank 16 modulo the realized q, short rise prime,
and P. This lower bound applies to the whole projected polynomial
and fixed linear row evaluation. A circuit producing only the
final 256 selected values or using automorphisms can avoid its
premises.
[Exact oracle](../../experiments/projected_return_oracle.py) ·
[Lean source](../../Mollu/AlignedTorus.lean)

An independent branch moved selection before the sparse switch
using a factored order-16 trace. Although the exact base support
checks pass with a new aligned prime, a zero modular phase under
a weight-32 secret can acquire an off-subring term `qX` when its
public components are lifted separately. The witness is in the
exact oracle. A narrower sparse FFT needs an additional
supported projection after the raise, or a key with compatible
structural support and its own security analysis. The current
B166 return acts on the already lifted phase.

The independently reaggregated projected short run uses
150,223,920 B of keys compared with 170,673,592 B for the
consumer-capped dense control. Its median diagnostic CPU is
144.821 ms compared with 178.4285 ms. The native measurements
have separate draws. Setup and diagnostics are outside the timed
carrier, and the recorded diagonal bytes are an allocation shape,
without peak residency measurement. The record only prices the
start of the real gain path. At the tested output level the gain
and value continuation cannot execute. Longer-ring key costs are
modeled. The stock controlled terminal comparator is B154 and
stronger paid transforms remain possible. Matched security, native
periodic evaluation, overall accuracy, and a next encrypted
model operation remain open.
[Recomputed evidence](../../benchmarks/batches-165-166-slot-transport-replay.json)
