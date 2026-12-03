# Batch 089 discrete lookup on eight attention logits

Frozen 2026-12-03 KST at `20a5af9` before the finite replay.
Reuse the public Stories260K model and vocabulary and independently
hidden previous and current tokens under the common-key client
feature allowance of Batch 086. For each head, absorb `1/√head_width`
into the public query features. The gap is a rank-at-most-nine
function of the two IDs, consisting of one eight-term query/key dot
product and one unary current-token correction. Test exact integer
dot arithmetic on unary dyadics at scale `2^20` and the correction
at `2^40`. Both arms can compute the same algebraic gap and defer
the common value and residual layout. Apply a different nonlinear
algorithm only to the eight scalar gaps. Use `f(g)=sigmoid(g)−1/2`
and identical linear completion through the actual W_O and residual.
Require at most `5e-4` absolute error on every one of 64 features for
all 262,144 ordered token pairs. Preserve the ordinary encrypted
RMSNorm/FFN successor and charge the handoff. A finite plaintext replay
qualifies only this numerical subgraph.
[Batch 086](086-two-private-token-rank.md) · [Quotient successor](079-output-residue-quotient.md)

For the discrete branch sample direct nearest tables at bin spacing
`2^-b` for `b=6,8,9,10,11,12`. For linear interpolation use
`b=2,3,4,5,6`. With `x_j=j·2^-b`, return quantized intercept and slope
`A_j=f(x_j)−x_jD_j`, `D_j=(f(x_j+2^-b)−f(x_j))/2^-b` at `2^16`.
Use constant centered tails for complete bins outside `[-12,12]`.
Choose the index with floor and retain the encrypted unrounded gap for
`A_j+gD_j`. This represents the offset by an affine line and still
requires encrypted index extraction, both table outputs, a return path,
and an encrypted product. For direct nearest tables use the same
plateaus, output scale, and public support `[-19,19]`.

Record nominal finite errors using exact dot words. Model a detected or
undetected input displacement of at most half a bin before choosing the
index. Enumerate the possible neighboring bins per head and propagate
absolute coefficient contributions through W_O. For interpolation the
original gap remains in the affine evaluation. Charge its movement as
separate incoming error when instantiating a backend. Verify every
reachable signed table coordinate and modular negacyclic alias.
Use 16 rotation steps per bin as a capacity probe for a displacement
of seven exponent steps and final rounding. The seven-step value comes
from a different observed Batch 038 profile. This is a conditional
screen, independent of a cryptographic guarantee or tail probability.
[Signed LUT fold](036-signed-activation-fold.md) · [Centered window and real masks](../decisions/batches-037-038.md)

For two affine outputs compare ordinary separate accumulators and a
one-rotation two-sector construction. The latter assigns the two
complete exponent intervals to disjoint sectors of one accumulator
and samples two coefficients after rotation. Charge its increased
degree, sample extraction for each value, and the return layout.
Interleaving the outputs at adjacent coefficients requires an exact
rotation residue. Continuous noisy input phases do not supply that
residue. Distinguish this construction from wider general bootstraps
or separately certified multi-value extraction. [FDFB](https://eprint.iacr.org/2021/1135) · [Multi-value functional bootstrapping](https://antonioguimaraes.org/publications/functional-bootstrap-tfhe/) · [Pinned round-trip scheme switching](https://github.com/openfheorg/openfhe-development/blob/v1.4.2/src/pke/examples/scheme-switching.cpp)

Use common-radius and per-head-radius odd Chebyshev approximations
of degrees `15,23,31,39,47,55,63,71,79`. Also include ten iterations
of an odd reweighted least-squares fit on 4,097 public nonnegative
grid points. Evaluate
the same full finite output contract. Rank successful controls by
consumed levels, then ciphertext products. Count an explicit shared
Chebyshev power DAG, a blocked Chebyshev division schedule, and the
actual relin identity and highest consumed Q level. Keep the
ordinary rotations and Q-prefix union for all shared consumers.
Account for public coefficient multiplies and rescalings, plus the
common value product. The gap normalization can be preabsorbed in
the public unary features. Report the nominal stage levels as a
modeled schedule with a finite clear accuracy test. Encrypted scale
alignment, precision, and security need their own checks.

Reject a shallow polynomial class using a finite exact dual witness.
For any one shared polynomial of degree at most 16 applied to the
eight unrounded gaps, couple the output errors using the eight actual
head contributions to each selected feature. Find a small candidate
set of constraints with public floating-point linear algebra, then
annihilate every polynomial column in exact rational arithmetic.
Enclose the centered sigmoid values at their archived binary64
inputs with adjacent correctly rounded Decimal exponential values.
The exact weighted residual divided by the weight L1 norm supplies a
lower bound on the maximum feature error. This theorem scope covers
the shared polynomial and the dyadic model coefficients at the
chosen finite constraints. Per-head polynomials, inputs with noise,
the slot codec and different nonlinear circuits have separate scope.

Proceed toward an encrypted hybrid only if a robust discrete profile
has an actual conversion path and competitive cost versus the
successful packed CKKS control. Count BR accumulator work, key
material, CKKS-to-LWE extraction, PBS followed by its small/large-key
switch, LWE-to-CKKS repacking and scale correction, and the
continuation. For a necessary cost screen compare optimistic expanded
external-product word traffic at rank one with the actual scheduled
CKKS gadget-product word model, fixing one P per CKKS operation and
the existing residual level 11 for the common suffix. Repeat one
relative-check calculation at the archived B036 LWE dimension 820.
One-digit classical CMUX work, Fourier/NTT material and serial key
reads are accounting units. They are neither clocks nor a proof
against all PBS or amortized strategies. Stop if the comparison has
no concrete backend advantage within the bounded CPU experiment.

## Decision

The exact logit recipe survives as a finite arithmetic result. The
largest gap word at scale `2^40` has magnitude 20,155,916,342,546
and uses 46 signed bits. The strict split modulus `40311832772609`
covers all observed words and is below the pinned B082 `Q₀`.
The maximum gap displacement from quantizing the unary operands
is `2.21434e-5`. The independent real-sine-and-cosine dot recipe
also matches the unquantized complex-rotation reference within the
declared `5e-13` check. Neither result supplies a BGV noise budget
or an encrypted switch from this fixed-point gap to a lookup index.
[Finite receipt](../../benchmarks/batch-089-two-token-lut.json)

The exact finite certificate gives maximum feature error at least
`0.0042565710937` for a shared degree-at-most-16 logit polynomial.
For each selected coordinate store the eight dyadic logits and
their dyadic post-projection weights implicitly through the pinned
model and the recorded coordinates. For degree `j`, let the row
column be `Σ_h w_h T_j(g_h/19)`. The replay solves for a rational
dual whose dot product with every column is zero. Its interval
dot product with the sigmoid target, divided by its L1 norm,
gives the lower bound. The receipt rounds that bound down to a
multiple of `2^-40`. This is a five-multiplicative-layer lower
bound for the shared polynomial in the gap variable under this
fixed output map. The bound's scope excludes polynomials with
different coefficients for different heads. [Correctly rounded exponential](https://docs.python.org/3/library/decimal.html#decimal.Decimal.exp)

The strongest complete finite CKKS schedule tested uses degree 47
with per-head public intervals and blocks in `T₁₆`. It achieves
`2.09942e-4` maximum and `1.08069e-5` RMS error. The explicit
blocked evaluation reuses the Chebyshev basis, consumes six levels
for the gate, and uses 16 encrypted products including the common
value product, plus 24 public coefficient multiplications in its
baby blocks. The multiplication source levels and coefficient
arrays are recorded individually. The unchanged relinearization
family has one maximum cap. It has no new Galois key for evaluating
the gate polynomial. At scale `2^34` the modeled gate runs from
level 19 to 13, the value product to 12, and the actual W_O pattern
to the ordinary level-11 successor. The common logit product
before level 19 requires one additional matched Q prime over the
20-prime receipt. The recorded candidate prefix checks that it is
distinct, prime and split. This schedule uses mathematical products
and specified rescale positions. Backend correctness, precision,
and the joint key distribution still need evidence.
[Native Chebyshev depth interface](https://github.com/tuneinsight/lattigo/blob/v6.2.0/utils/bignum/polynomial.go) · [Ordinary level contract](088-restored-commuted-layer.md)

The best discrete branch by the frozen geometry uses affine bins
of width `1/16`, 512 folded cells, and a degree-8192 accumulator
with 16 exponent positions per cell. It attains `9.50507e-5`
nominal error and `2.04186e-4` conditional worst adjacent-bin
envelope. The `1/8` arm passes only at the nominal index. The
first passing nearest table under the same displacement condition
has width `1/1024` and degree 524,288. The clipped affine lookup
thus reduces the conditional table geometry substantially. Its
intercept and slope use signed words up to 17 bits at scale `2^16`.
An equal incoming error on both returned coefficients would need
to be below approximately `4.85e-6`, even if other backend errors
used none of the remaining margin. The available margin also has
to cover drift in the retained original gap, the affine product,
the common value product, W_O, and previous approximation error.
The envelope requires one realized bin per head for both returned
coefficients. At `(425,259,20)`, allowing either neighboring bin
separately for the intercept and slope gives a feature-error
witness of `0.01383635`. Separate accumulators must consume the
same extracted LWE phase and use identical index arithmetic.

| Side | Conditional geometry | Logical work before bridge costs |
|---|---|---:|
| Packed CKKS | Degree 47, one shared relinearization family | 330,301,440 gadget row words |
| Separate folded accumulators | 16 blind rotations of degree 8,192 | 429,916,160 expanded row words |
| One-rotation two-sector table | 8 blind rotations of degree 32,768 | 859,832,320 expanded row words |

The discrete estimates instantiate an unseeded rank-one, single-digit
classical row traversal at the archived dimension 820. Block and
batch methods may reorganize that traversal. The CKKS side sums
the native singleton row geometry at every used prefix. The table
compares word-count proxies for different operations and gives
no measured latency or DRAM traffic. The separate folded accumulators
come to 1.30× the modeled CKKS count before either scheme switch,
16 returned LWE samples, repacking and the affine product. The
multi-value follow-up below improves this modeled work comparison.
[Archived small torus profile](../../benchmarks/batch-036-tfhe-macos-arm64.txt) · [BatchBoot packed alternative](https://www.usenix.org/system/files/conference/usenixsecurity26/sec26_prepub_li-zhihao.pdf)

An idealized full-prefix geometry does leave a memory question.
With slots indexed by `head+8·feature`, the dot folds use rotations
8, 16 and 32. Each also has a lower-prefix use in W_O. Reusing the
same identities, a hypothetical affine return at level 14 instead
of a level-19 polynomial input saves 365 MiB of raw material in
three capped rotation keys and one relinearization key. Its
single-digit folded BSK charges 205 MiB before all conversions.
The remaining raw budget for every additional bridge key and cap
increase is 160 MiB. A two-sector BSK alone exceeds that potential
saving. This is a conditional shared-material budget with an ideal
level-14 return. The required live basis, converting keys, output
precision and actual memory remain unverified.

Stop this hybrid before encrypted evaluation. The pinned OpenFHE
round trip demonstrates small-precision arbitrary evaluation and
records separate large-precision sign or decomposition support.
The affine candidate needs a centered input domain and a 17-bit
output codec on the same protected round trip. There is no
qualified adapter for that contract in this batch. It would have to
extract eight LWE gap samples, retain the original encrypted gaps,
return both coefficients in compatible CKKS lanes, and charge the
encrypted affine product. Scalar bodies, rounded bins or selected
table windows should never be released to the evaluator. A full
security argument must cover the actual source and destination
secrets, evaluation keys in both directions, blind-rotation keys,
error tails, access patterns, and malformed client input.
[Pinned conversion example and precision domains](https://github.com/openfheorg/openfhe-development/blob/v1.4.2/src/pke/examples/scheme-switching.cpp)

## Reproduction

Replay the pinned checkpoint under Python 3.12.10 and NumPy 2.3.5
on the recorded Darwin ARM64 host. The finite pair sweep uses one
configured BLAS worker. The exact certificate regenerates from
public coordinate IDs, the archived weights and exact arithmetic.
This checks numerical geometry and the stated mathematical scope.

```sh
mkdir -p .check/b089
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 \
  .check/b023/python/bin/python -m experiments.stories_two_token_lut \
  --checkpoint ../prune-fhe/build/session-v2/assets/stories260K.bin \
  --b082-qualification benchmarks/batch-082-first-layer-qualification.json \
  --b036-receipt benchmarks/batch-036-tfhe-macos-arm64.txt \
  > .check/b089/lut.json
cmp .check/b089/lut.json benchmarks/batch-089-two-token-lut.json
```

## Frozen multi-value follow-up

On 2026-12-03 KST, after the first replay and before this check,
hold the selected `1/16` table, folded degree 8192 and original
finite gate fixed. Test the established Carpov multi-value
bootstrap with a shared test vector `Δ/2·(1+X+⋯+X^{N-1})`,
where `Δ=2^-17` is the torus spacing per output word. In the
negacyclic quotient, multiplying by `(1-X)` takes that all-ones
polynomial to 2. For each of the two folded public table
polynomials `F`, compute `(1-X)F`. This gives `Δ·X^a F` from the
same rotated accumulator with two public polynomial products.
Replay the exact difference identity across every coefficient
and verify the same bin and output coordinates as the first
replay. Record each difference polynomial's L1 and L2-squared
norms, which govern conditional deterministic and iid-error
accounting respectively. Use the deterministic requirement
on the post-rotation torus error per coefficient. Leaving
all other backend errors at zero, it must satisfy
`2·M·η·(||D_A||₁ + 19·||D_D||₁) ≤ remaining feature margin`,
where `M` is the observed finite output sensitivity. Compare
the eight-rotation expanded word proxy including 32 public
component products against the same CKKS schedule. The proxy
cannot establish a complete hybrid advantage without the
two-way switching path, actual error tail and comparable key
exposure. The multi-value bootstrap and using linear and
saturated sections for sigmoid already appear in the literature.
[Guimarães, Borin and Aranha, §2.3.2, Algorithm 5 and Fig. 2](https://d-nb.info/1228596468/34#page=8)

## Multi-value result

Both recovered tables match every one of the 9,776 signed exponent
positions, using one shared realized selector for the intercept and
slope. Their difference polynomials have 368 and 298 nonzero
coefficients and L1 norms 65,536 and 32,758 respectively. With
the remaining margin after finite interpolation, the conditional
per-coefficient torus bound is `7.04e-11` before other errors.
The L2-squared norms in the receipt support a separate stochastic
analysis if the coefficient-error law can be justified.

Multi-value extraction reduces the modeled work to eight degree-8192
blind rotations, 214,958,080 expanded row words and 262,144 public
component-product words. The total is 65.16% of the CKKS gadget
row-word proxy before conversion. It retains the
16 returned samples, repacking, scale correction and post-return
product. The raw BSK model is the same as ordinary folded tables.
The arithmetic path now clears this initial work comparison. A
future encrypted check needs a supported input modulus-switch
window and measured blind-rotation and shared extraction error
for both coefficients under genuine masks. It also needs a
compatible packed level-14 return to realize the memory hypothesis.
The established construction is the appropriate baseline for that
test. This batch supplies finite model evidence and an executable
noise and geometry target for it. [Raw multi-value record](../../benchmarks/batch-089-two-token-lut.json)
