# Independent review of Batches 042–044

The selected-coordinate Batch 044 comparison supports a one-limb BGV
result for the frozen terminal classifier and the uniform coefficient
error contract. It uses half the input and output wire bytes, up to
fixed serialization overhead, and the paired medians favor BGV after
both recipients switch to selective reconstruction. The equal-width
sampled control has identical wire bytes and similar complete phase
times. The advantage depends on the precision policy and its certified
limb counts in this construction.
[Uniform selected run](../../benchmarks/batch-044-uniform-selected-m1max.json) ·
[Equal-width control](../../benchmarks/batch-044-sampled-q56-m1max.json)

## Algebra and backend correspondence

The mask-free Batch 042 layout holds query and class-pair tile fixed
under rotations by multiples of 64. Each sum doubles the covered
feature interval for that tile and query. The executable clear gate
passed. The encrypted artifact checks all 32 held-out and 20 extremal
inputs, including padded and repeated slots. At widths 1, 8, 16 and 32
I recomputed BGV/CKKS paired online medians of 1.00377, 1.00111,
0.99983 and 0.99919. Both schemes use one reusable bank of 5,506,630
serialized key bytes. Their 1, 1, 2 and 3 degree-one outputs require
7, 7, 13 and 19 online rotations respectively. This gives a stronger
slot-domain comparison for the later common coefficient layout.
[Frozen striped comparison](../batches/042-class-stripes.md) ·
[Striped samples](../../benchmarks/batch-042-striped-digits-m1max.json)

The Batch 043 requester transform is invertible on the input words.
Pixel 32 provides an anchor. The 63 subsequent differences recover
each remaining pixel by telescoping. Edge 31 has zero weight in all
classes, including the sum class. Expressing the old linear form in
these variables produces the negative suffix sums and the total
linear weight at the anchor. A quadratic term aimed at target class
\(t\) has exponent difference \(c-t+s(a_i+a_j-2a_k)\). The largest
absolute difference is \(728s+s-1\), equal to 3,644 and 7,289 at the
two chosen geometries. Both are strictly below the corresponding
ring degree. Thus a term can reach a target only when the signed
exponents agree as integers. The residue modulo \(s\) identifies
the class and the ternary words isolate the diagonal of the square.
The linear case has the shorter difference \(c-t+s(a_i-a_k)\).
[Frozen coefficient comparison](../batches/043-coefficient-quadratic.md) ·
[Exact layout checks](../../benchmarks/batch-043-coefficient-exact.json)

The Lean midpoint theorem has the frozen conclusion of equality of
ternary words for arbitrary indices. The modular target theorem uses
the frozen class and no-wrap inequalities. The targeted Lean check
passed and each theorem reports only propext and Quot.sound.
The examples cover both geometries. These are arithmetic isolation
results. Backend evidence comes from the tested coefficient and
metadata correspondence to stock tensor evaluation, including all
44 fixtures for each arm of the Batch 043 profile screen.
[Lean statements](../../Mollu/ProgressionPacking.lean) ·
[Screening result](../../benchmarks/batch-043-coefficient-profiles-m1max.json)

The evaluator factors \((c_0+c_1 S)^2E+(c_0+c_1 S)L+B\) in the
encrypted phase variable \(S\). It uses five pointwise polynomial
products per output group, plus two common input Montgomery
conversions. The stock schedule uses three pointwise products
for the square and five per group. Centered BGV preparation
uses \(T^{-1}\) in the plaintext and folds the public tensor
factors of \(T\) into the linear and quadratic masks. This
preserves the phase expansion. The native coefficient encoder
first takes nonnegative residues modulo \(T\). The same-ciphertext
isolation recovers all scores on 44 of 44 inputs at each screened
width with centered public operands. The native lift fails all 44
at each width. The check of 119 negative mask coefficients includes
\(-5\) versus \(65,532\) at \(T=65,537\). Fresh centered inputs are
also tested separately. This isolates the public-operand effect
from the secret and the realized noise draw. The uniform BGV
guarantee uses the fully centered input and public operands.
[Isolation receipts](../../benchmarks/batch-044-lift-isolation-m1max.json) ·
[Pinned BGV coefficient encoder](https://github.com/tuneinsight/lattigo/blob/v6.2.0/schemes/bgv/encoder.go)

## Uniform coefficient errors

For fixed encoded image \(F\), define
\(A=[(L+2EF)e]_t\) and \(B=[Ee^2]_t\). The linear term is bounded
by \(19(\|L\|_1+2\cdot 1024\|E\|_1)\), using a negacyclic
signed permutation for coefficient extraction and the 64 input
words of magnitude at most 16. The quadratic coefficient is an
inner product between \(e\) and a signed permutation of \(Ee\).
Multiplication by \(E\) has operator norm
\(\max_{\zeta^N=-1}|E(\zeta)|\) under unitary Fourier evaluation.
At each odd root of unity \(E^*(\zeta)=\overline{E(\zeta)}\).
The fourth power \(|E(\zeta)|^4\) is bounded by the coefficient
\(\ell_1\) norm of the integer negacyclic product \((EE^*)^2\).
The resulting integer norm ceiling times \(N19^2\) bounds \(B\).
This argument allows arbitrary correlations in \(e\). The pinned
symmetric encryptor samples one error polynomial before the NTT
and uses common signed samples across the Q limbs. Its small-error
path accepts magnitudes through 19.2 before rounding, yielding
the assumed integer support through 19.
[Precision oracle](../../experiments/coefficient_precision.py) ·
[Pinned symmetric encryptor](https://github.com/tuneinsight/lattigo/blob/v6.2.0/core/rlwe/encryptor.go) ·
[Pinned Gaussian sampler](https://github.com/tuneinsight/lattigo/blob/v6.2.0/ring/sampler_gaussian.go)

I independently recomputed the range endpoints with min and max
dynamic programs over the 17 pixel values along the path opened
by edge 31. The largest centered CKKS score radius is 21,267.
The corresponding BGV radius is 20,073 with the joint output
basis, including the total score interval \([-1905,8769]\)
before centering. Each centered transmitted score has magnitude
less than \(40,961/2\). Subtracting the first nine exact scores
from the exact sum restores the original last score. I also
recomputed the squared-adjoint norm using a separate signed
integer convolution with radix packing. It gives operator
ceilings 116 and 100 for BGV and 116 and 115 for CKKS.
[Joint-score basis](../../benchmarks/batch-041-joint-digits-basis.json) ·
[Precision receipt](../../benchmarks/batch-044-uniform-coefficient-precision.json)

The BGV centered residue before reducing modulo \(T\) is the
ideal score plus \(TA+T^2B\) whenever the bound fits the open
centered Q interval. The strict sufficient Q lower bound is
575,568,640,098,175,452. The realized 59-bit prime is
576,460,752,303,415,297. The CKKS raw error is \(A/D+B/D^2\).
The first dyadic D satisfying the chosen public upper bounds
is \(2^{26}\), giving respective error bounds 0.213852 and
0.212149 after rounding those bounds upward for display. Its Q
product is 295,150,579,231,628,615,681 at the exact two primes in
the receipt, above 191,558,017,411,797,311,488. The adjacent
smaller balanced request fails the sufficient centering bound.
These are the selected profiles under this norm analysis.
The Go loader checks the model hash, geometry, modulus, centers
and strict Q inequalities. The Python replay reproduces the
certificate arithmetic. [Precision receipt](../../benchmarks/batch-044-uniform-coefficient-precision.json) ·
[Profile binding](../../experiments/quantized/centered_coefficients_test.go)

I independently evaluated the supplied \(\pm19\) coefficient
error vector in the integer ring. For fixture zero and class
zero it gives \(A=2,876,980\) and \(B=2,396,318\). At the named
single Q60, the unwrapped phase is 31,079,867,485,556,894 and
the error is approximately 0.6859256 raw score units. This
exceeds both 0.25 and the nearest-integer decision threshold.
The witness uses the original basis, this geometry and the
declared dyadic score guard. For the report's broader one-limb
range, \(D\ge256\) uses the score guard to exclude wrap, and
smaller dyadic D uses the additional Q floor of 799,167,805.
The Go test constructs a zero-mask ciphertext at the prescribed
phase and compares the exact coefficient. The same error vector
passes on two-limb CKKS and gives zero residue error on centered
BGV. This establishes an admissible-phase counterexample for the
named contract. Probability of failure under the sampler and
alternative CKKS bases or layouts are separate questions.
[Constructed witness](../../benchmarks/batch-044-uniform-coefficient-precision.json) ·
[Witness check](../../benchmarks/batch-044-coefficient-witness.txt)

## Timings, wire cost and control strength

The following ratios pair inputs within each independent key
block. Each Batch 044 arm uses four fresh key blocks in ABBA
arm order and eight measured held-out inputs per block after
one extrema warmup. The 32 observations per arm share eight
public images. Evaluator timings start after encryption and
end before decryption. Complete phase timings include client
encoding, encryption, evaluation, decryption and decoding.
Selected-decode runs also round and gate the integer outputs.
Setup and transport sit outside the timers. The reported
serialized sizes count full objects. All runs are diagnostics
without a host reservation.

| Batch 044 control | Paired median online BGV / CKKS | Paired median complete BGV / CKKS | Input and output bytes BGV / CKKS |
| --- | ---: | ---: | ---: |
| Uniform, stock decode | 0.49203 | 0.11263 | 263,130 / 525,338 |
| Uniform, selected decode | 0.48933 | 0.44958 | 263,130 / 525,338 |
| Sampled, equal Q56 with selected decode | 1.05594 | 0.99259 | 263,130 / 263,130 |

The stock complete-phase difference is sensitive to whole-ring
big-integer coefficient reconstruction in the CKKS decoder.
Selected decoding retains the full inverse NTT and reconstructs
five coordinates per output group in each protocol. Its stock
correspondence checks on extrema warmups and the prescribed
phase witness pass. Adding integer rounding to the selected
path charges the full returned score recovery. In the selected
uniform run, individual median elapsed times are 60.001 and
142.354 microseconds online and 325.438 and 752.396 microseconds
over the complete timed phases. All four block medians favor BGV
in those phases. Individual online ratios range from 0.244 to
2.028. The strongest same-policy uniform comparison is the
selected-decode run. Process-loop allocations and CPU include
untimed serialization and gates. Allocations measure heap churn
rather than peak residency. Both arms use zero evaluation-key
bytes. [Stock run](../../benchmarks/batch-044-uniform-stock-m1max.json) ·
[Selected run](../../benchmarks/batch-044-uniform-selected-m1max.json) ·
[Equal-width run](../../benchmarks/batch-044-sampled-q56-m1max.json)

Batch 043's common two-prime comparisons have paired median
online ratios of 0.96893 and 1.00175 at degrees 4,096 and 8,192.
Within each profile the schemes use equal wire bytes. The
rotation-free coefficient evaluator works in both schemes
and reduces the large striped evaluator time in this diagnostic.
A one-limb CKKS profile at degree 4,096 passed the Batch 043
sampled screen even at the Q52 request. Batch 044's centered BGV
also passes sampled Q52 in the lift study. The unreserved
comparisons and sampled screens support a distinction between
the uniform one-limb advantage and the equal-width observations.
[Degree 4,096](../../benchmarks/batch-043-coefficient-n4096-m1max.json) ·
[Degree 8,192](../../benchmarks/batch-043-coefficient-n8192-m1max.json) ·
[Profile screen](../../benchmarks/batch-043-coefficient-profiles-m1max.json)

## Security, release and extension

The coefficient arms issue a private symmetric key at the requester.
They expose an ordinary RLWE input ciphertext and public functions
of that ciphertext, with no auxiliary modulus and no evaluation
or bootstrap material. This gives the usual conditional privacy
argument against the evaluator under multi-sample decisional RLWE
for its observed input transcript. Concrete deployment estimates
and backend refinement remain open. The different Q products
prevent treating the uniform measurement as a controlled concrete
security comparison. The release assumes one recipient who holds
the secret key, supplies its own images and knows the model weights.
It exposes the full output polynomial to that recipient. A secret
model, different recipient or decryption oracle requires a different
game. [Frozen release contract](../batches/043-coefficient-quadratic.md) ·
[Uniform experiment](../batches/044-centered-coefficients.md)

I independently reproduced the continuation counterexample by
integer negacyclic multiplication. On held-out fixture zero the
centered class-zero value is 1,766 and its square is 3,118,756.
Directly squaring the full output polynomial gives 2,009,904,042
at degree 4,096 and \(-6,685,897,136\) at degree 8,192 in coefficient
zero. Both discrepancies survive reduction modulo 65,537. The
extra coefficients couple into the next nonlinearity. A deeper
application needs an explicit conversion or projection with its
own cost and security accounting. Cheetah already removes
rotations for linear layers through coefficient packing. Interval
encoding is a related product-isolation precedent. Here the
measured result covers the ternary-word square and signed one-limb
precision path on the trained terminal classifier. Wider application
or scheme-level novelty remains open.
[Exact continuation counterexamples](../../benchmarks/batch-043-coefficient-exact.json) ·
[Cheetah](https://www.usenix.org/conference/usenixsecurity22/presentation/huang-zhicong) ·
[Interval encoding](https://eprint.iacr.org/2026/485)

## Independent replay

I ran the clear striped test and the Batch 044 precision witness
with selected-vs-stock checks, compared both Python oracles byte
for byte to their receipts, and checked the Lean theorem types and
axiom dependencies. The independent interval, norm, witness and
next-square computations above use the frozen weights and noise
mask. The bench ratios are recomputed from archived raw pairs.

~~~sh
python3 -m experiments.coefficient_digits | cmp - benchmarks/batch-043-coefficient-exact.json
python3 -m experiments.coefficient_precision | cmp - benchmarks/batch-044-uniform-coefficient-precision.json
cd experiments/quantized
GOGC=100 GOMAXPROCS=1 go test -mod=readonly -p=1 -count=1 -v \
  -run '^TestBatch(042StripedDigitsClear|044CoefficientPrecisionWitness)$'
~~~
