# Batch 216 · Query CRT for a rotation-free head fold

Frozen 2026-12-04 KST against `ff0f9b57a479f20fe8f7ad69085c89bfced906a8`.
Batch 211 separates physical layout from the ideal scalar noise
envelope. Batch 214 tests a prepared one-query coefficient fold. Ask
whether a common polynomial can fold the heads of many independent
queries without rotating across heads or conflating the queries.

## Construction and fixed catalog

Use the two centered fields `t=40,961` and `t=50,177` and
`Q0=87,961,108,481`. Take the 32 occupied B168/B211 token pairs in
their frozen order and keep the warmup out of this catalog. Retain the
same F13 differences and F30 high and F46 fine chart codes at the
nominal B211 addresses. Divide this packet into contiguous batches of
sizes `b=1,2,4,8,16,32` in turn. Work at degree `512 b` with
`Y=X^512`. For each field evaluate `Y` at the distinct odd powers of
the smallest primitive `2 b`-th root obtained from the smallest
quadratic nonresidue. These CRT factors separate queries. Interpolate
each head gain and each feature/head value vector in the degree-`b`
subring, and use the centered representative of each resulting
coefficient. Interpolate the summed mean directly at the high weight.

Use gain positions `X^h` and value positions `X^(8f+7−h)` with
coefficients in that subring. One ambient multiplication contributes
only the same-head terms to `X^(8f+7)`. The coefficient in that
position is a degree-`b` polynomial in `Y`. A carry in the low
exponent can only move to positions 0–6. Decode each of the 64 selected
residue channels at the public query roots, and compare every occupied
field result with its direct integer dot and high mean.

This combines coefficients within each query and CRT across queries.
The encoding is an instance of established local convolution and
reverse feature-block placement. The comparison here concerns the
integer lift and errors of the prepared BGV phase. [NeuJeans §3.2,
Theorem 4](https://arxiv.org/pdf/2312.04356#page=7) · [Cheetah §3.1,
equations 4–5](https://www.usenix.org/system/files/sec22-huang-zhicong.pdf) ·
[B211](211-factored-noise-maps.md)

## Decision gate

Check a noiseless BGV phase by centering the actual integer convolution
after the decoder's multiplication by `t`. Interpolate plaintext
inputs coefficientwise over `t` before lifting and postpone all
reductions over `Q0` to the exact decoder. Then grant perfect
gain, mean, final lowering and relinearization. Give each independently
variable value-phase coefficient an error of at most one. For output
coefficient `i`, the integer decoder argument is its noiseless
convolution plus `t·[A E_D]_i`. The sharp radius of that term is
`t ||A||_1` at every selected coefficient. A negacyclic
convolution pairs the gain coordinates bijectively with value-error
coordinates for a fixed output. Reconstruct an actual full error
vector at the first reported failing corner and check the resulting
query residues, keeping the centered wrap separate from any
accidental field equality. Exact endpoints in either direction are
attainable. The worst-case box needs every selected coefficient to
decode, rather than every coefficient sharing one failing corner.

Admit a size only if both fields and both channels pass clean and
all selected corners remain within the centered interval. Test the
note that absent wraps suffice and that a first genuine residue
failure closes the stated uniform box. Independently give the largest
value-only integer radius certified by the same no-wrap condition
on each catalog element. The gate uses pinned nominal public data
with a deterministic coefficient box. It grants an ideal gain and
no local remainder and does not assert probability of the witnesses.

Report per-packet product count, active residue count, and dense
public interpolation and output obligations. A smaller ring needs
its own security analysis. A throughput claim needs preprocessing,
actual encrypted gain assembly, output handling and a matching
encrypted continuation. This finite screen will choose at most one
future packed shape. It will not run an encrypted or performance
campaign.
