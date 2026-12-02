# Batch 047 independent review

The small-message-ring BGV path returned exact hidden values and all ten
integer scores in the checked workloads. The stronger equal-footprint
CKKS controls passed every accuracy gate and tied BGV's serialized size.
BGV's paired median latency ratios of 0.982707 against standard CKKS and
0.966440 against real CI-CKKS both missed the 5% target. The earlier
positive diagnostic result remains scoped to its particular profiles,
including the divisible-modulus standard control. The original
two-prime CKKS arms failed the frozen extrema gate. Both follow-ups
used previously seen images under new keys.
[Frozen protocol](../batches/047-scalar-column-protocol.md) ·
[Fresh raw results](../../benchmarks/batch-047-columns-fresh-m1max.json) ·
[Passing prefix follow-up](../../benchmarks/batch-047-columns-prefix-followup-m1max.json) ·
[Equal-footprint follow-up](../../benchmarks/batch-047-columns-equal-footprint-m1max.json)

## Layout and arithmetic

The first linear map uses 57 pixel indices. The endpoints of its 24
active squared differences bring the total to 64. The evaluator forms
those differences under encryption and shares each square across the
first layer's output columns. The second layer shares ten additional
squares. The server produces degree-two hidden and degree-four output
ciphertexts, with ten output columns and no rotation or relinearization
keys. Raw-pixel linear weights have 354 nonzero entries in the first
map. The global anchor raises this to 591. The independently replayable
forest catalog retains 64 columns and finds two nondominated root costs
over 414,720 assignments. Its lowest-term choice trades 24 encrypted
subtractions for 31 more weighted joins and 34 additional nonunit
linear terms under the declared count. This supports keeping the raw
pixel schedule for the implemented comparison.
[Scalar evaluator](../../experiments/quantized/two_stage_columns_test.go) ·
[Forest catalog](../../benchmarks/batch-047-forest-basis.json)

For BGV let `U = T·phase(c)` modulo the ciphertext modulus. The
centered input lift has integer witness `U = M + T·e`. The standard
tensor multiplies the coefficient convolution by `T`, so the normalized
phase after the square is `U²`. The Go degree-two square sums the six
distinct products and doubles each off-diagonal product. The first
Montgomery operation on an ordinary NTT word with the constant `T·R²`
yields `T·word·R`. The second Montgomery operation on the other
ordinary NTT word leaves `T·product`. A terminal round drop removes
the centered residue of each ciphertext component before dividing by
the dropped prime. Its contribution to the normalized phase is the
sum of those remainders weighted by the actual secret powers and `T`.
The two Lean statements establish the tensor identity and the lowering
identity from the component quotient equations. Centered representative
selection and the Go loop are separate implementation obligations.
[Lean statements](../../Mollu/KeylessColumns.lean) ·
[NTT kernel and scale metadata](../../experiments/quantized/two_stage_columns_test.go)

## Small-ring codec

The BGV message ring has degree `m=512` in the small-slot path, with
`Y=X^g` and `g=N/m=16`. The encryption key, mask and sampled error
remain full degree 8,192. The evaluator carries out both squares at
that degree. Only the trusted client's codec uses a smaller ring.
For each prime, the preimages of a small root in the large ring differ
by successive powers of a primitive `g`-th root. Averaging their phase
values with the modular inverse of `g` keeps exactly the coefficients
at indices divisible by `g`. Lattigo's standard NTT groups these fibers
in contiguous blocks. The implementation maps the blocks to the
actual small-root order by evaluating `X^g` and `Y` and checks every
fiber. The differential test checks the dense-phase average against a
full inverse transform and stride extraction. It also compares sparse
expansion with the full transform of the same embedded coefficients.
I reran that check and the small encrypted scalar regressions locally.
[Codec and differential test](../../experiments/quantized/two_stage_column_codec_test.go)

The phase projection `π` is linear over the small ring. For decomposed
polynomials `f=Σ X^i f_i(Y)` and `h=Σ X^i h_i(Y)`, its product rule is
`π(fh)=f₀h₀ + Y Σ_{i=1}^{g−1} f_i h_(g−i)`. Thus dense error cosets
still affect the retained phase through the nonlinear stages. Projection
is performed after full-degree decryption with the actual secret, then
centered CRT conversion selects the representatives of the retained
coefficients. Ignored coefficients can wrap without changing that
last coordinatewise conversion. Sustaining the current rounding
envelope still requires the full-degree error and secret bounds.
The inverse transform and small-ring extraction save codec work. The
actual serialized ciphertexts preserve their full-degree shapes.
[Codec phase path](../../experiments/quantized/two_stage_column_codec_test.go) ·
[Normalized trace and coefficient extraction precedent](https://cic.iacr.org/p/3/2/16/pdf#page=22) ·
[Lattigo sparse NTT mapping](https://github.com/tuneinsight/lattigo/blob/v6.2.0/core/rlwe/utils.go#L185)

The exact envelope replay bounds a raw input coefficient by 2,875,411
using the centered lift and error magnitude at most 19. It uses twice
that bound for a server-formed difference and the ordinary negacyclic
product bound at N=8,192. The final normalized-phase modulus required
by this sufficient envelope is
`589271732748302717599488986891076117327993` before rounded drops.
The realized three-prime 144 profiles with zero or one drop pass.
The 108 and 116 profiles and the 144 two-drop output fall outside the
deterministic proof. Their observed exactness is sampled. The replay
also checks a prospective 60+41+41 basis for two drops on a per-secret
Fourier event with probability of exception less than `2^-40`. That
result assumes independent centered secret coefficients bounded by one.
The proposed basis has no encrypted execution evidence. The actual
keyless BGV-108 path still lacks a uniform phase-noise certificate.
[Exact bound and realized pilot primes](../../benchmarks/batch-047-column-bounds.json)

## Rejected controls and exact window counterexample

The original full-slot exact arm lost to the fastest sparse standard
CKKS pilot. The follow-up added small-slot BGV and the nearest
one-drop standard control at identical serialization size. The fresh
four-arm receipt follows ABDC, BCAD, CDBA, DACB and carries the exact
fixture hash. Both BGV arms pass all warmups and timed gates. The
standard one-drop arm fails extrema warmups in key blocks 0, 1 and 3
with maximum raw complex error 0.298914. The no-drop arm fails blocks
0 and 1 with maximum 0.279164. Their mixed-input timed batches pass.
The complex error contract checks distance to the real raw score as
well as real-logit rounding. The ordinary arms therefore have useful
diagnostic observations and fail the frozen acceptance gate. The four
max-width packed pilot controls also fail their extrema gates.
[Adaptive pilot](../../benchmarks/batch-047-columns-adaptive-pilot-m1max.json) ·
[Tied-footprint timing and failures](../../benchmarks/batch-047-columns-fresh-m1max.json) ·
[Packed screens](../../benchmarks/batch-047-columns-packed-control-m1max.json)

Uniform repetition of each of two allowed inputs exposes the tight
two-prime standard profile's ideal centered-window obstruction.
The inputs are extrema 1 and 19, or indices 65 and 83 in the combined
archive. I recomputed the corresponding class-nine scores `−15999` and
`95662`. In a constant-query batch, the noiseless returned polynomial
is constant at scale `Δ^4`, where `Δ = 2^25`. A common public center
requires fitting the score gap 111,661 in the available raw span
`floor((Q−1)/Δ^4) = 65,536`, at exact modulus
`Q = 83076749736972810883441655069147137`. The declared center 17,201
puts the scores at −33,200 and 78,461. A terminal drop alone leaves
the normalized raw span unchanged. The ideal obstruction applies to
this scale and centered release across the uniform admitted inputs.
In the separate encrypted witness, both repeated BGV inputs returned
exactly while the one-drop standard CKKS outputs had maximum errors
65,536.09949 and 65,536.34011. Sampled mixed-image success cannot
remove the uniform-input obstruction.
[Uniform-input raw witness](../../benchmarks/batch-047-columns-uniform-window-m1max.json) ·
[Witness evaluator](../../experiments/quantized/two_stage_columns_test.go)

## Passing exact-prefix diagnostic comparison

The larger standard CKKS control appends 65,537 to the realized
BGV-108 Q basis, consumes that prime at the hidden boundary and
retains both original limbs on output. Its pilot passes. The CI
control uses a distinct real ring and an early and terminal drop.
The follow-up reuses the two 512-image groups with four freshly
generated independent key blocks and separate extrema warmups.
I checked that the raw profiles follow ABC, CBA, BCA, ACB, balancing
each pair's relative order, and independently recomputed the times,
ratios, gates and bytes. Both whole-workload observations in every
block and each warmup pass. Timing uses one thread on M1 Max with
Go 1.25.2 and `GOGC=100`, without an eligible resource reservation.
[Standard prefix pilot](../../benchmarks/batch-047-columns-prefix-pilot-m1max.json) ·
[Follow-up raw observations](../../benchmarks/batch-047-columns-prefix-followup-m1max.json)

| Path | Complete ms | Server stages ms | Request bytes | Response bytes | Max raw complex error |
| --- | ---: | ---: | ---: | ---: | ---: |
| BGV-108 sparse | 56.258 | 25.135 | 16,798,592 | 3,280,460 | 0 |
| Standard CKKS-124 prefix | 91.729 | 35.994 | 25,188,224 | 6,557,660 | 0.007522 |
| Real CI-CKKS-128 sparse | 81.424 | 43.130 | 25,188,224 | 3,280,460 | 0.061812 |

Complete medians include quantization, encoding, encryption, both
server layers, and rounded client release. Setup, extra hidden checks,
and physical network transport are outside those clocks. Setup medians
are 11.723, 2.341 and 2.732 ms in table order. Serialized byte sizes
charge all 64 input and ten degree-four output ciphertexts. The three
paths have zero serialized evaluation-key bytes, so the byte difference
is independent of bank amortization. BGV saves 11,666,832 bytes against
standard CKKS and 8,389,632 against real CI-CKKS. Allocation counters
cover the sample loop including the untimed hidden checks. This run
records allocation churn and serialization size, with RSS unmeasured.
[Comparison and stage attribution](../../benchmarks/batch-047-columns-prefix-comparison.json) ·
[Measurement boundary code](../../experiments/quantized/two_stage_columns_test.go)

The eight paired BGV/standard complete-time ratios have median
0.615083 and key-block medians 0.618366, 0.610026, 0.618339 and 0.612198.
The paired median difference is −35.165 ms. BGV/CI has median 0.689045,
key-block medians 0.696599, 0.680881, 0.702758 and 0.691170, and median
difference −25.272 ms. Each arm runs two workload observations under
one key in each block. The four key blocks are the independent units.
The relative-order strata agree in direction. This comparison is a
workload-specific diagnostic result under new keys and reused images.
[Paired observations](../../benchmarks/batch-047-columns-prefix-comparison.json)

## Equal-footprint control and disposition

Standard and real CKKS use the exact ordered primes
`[1152921504606748673, 1152921504606683137]`, input scale `3·2^24`,
and one terminal drop. At that scale the ideal raw centered window is
about 207,126 units wide, above the demonstrated 111,661-unit gap.
Both wider profiles pass the pilot and every diagnostic follow-up gate.
I independently checked the fixture and receipt hashes, ABC, CBA, BCA,
ACB order, all 12 warmups, and all 24 timed evaluations. All three
arms use the same N=8,192, two input limbs, one output limb, zero
evaluation-key bytes and 20,079,052 serialized request-plus-response
bytes. The follow-up reused the validation groups with fresh key
blocks and the existing diagnostic timing classification.
[Wider pilot](../../benchmarks/batch-047-columns-equal-footprint-pilot-m1max.json) ·
[Equal-footprint raw observations](../../benchmarks/batch-047-columns-equal-footprint-m1max.json)

| Path | Complete median ms | Server stages median ms | Setup median ms | Max raw complex error |
| --- | ---: | ---: | ---: | ---: |
| BGV-108 sparse | 55.904 | 24.788 | 11.411 | 0 |
| Standard CKKS-120 sparse | 56.964 | 29.416 | 1.741 | 0.194798 |
| Real CI-CKKS-120 sparse | 58.070 | 30.226 | 2.520 | 0.225652 |

The independently replayed paired median complete-time differences
are −0.978 ms against standard CKKS and −1.944 ms against CI-CKKS.
All four key-block median ratios favor BGV in each comparison, and one
paired standard-CKKS observation favors CKKS. Neither comparison
meets the practical latency target. The byte result is a tie. BGV's
higher setup costs sit outside the measured complete interval and are
material where a key serves few requests. The equal-footprint result
supersedes a general cheaper-and-faster claim. The earlier exact-prefix
result still establishes a useful diagnostic advantage within its
specific modulus and layout comparison.
[Comparison and setup data](../../benchmarks/batch-047-columns-equal-footprint-comparison.json)

## Security and contribution

The exact ordered standard moduli are the same first two primes in
both arms, with the CKKS arm appending the public prime 65,537. Both
use the same standard negacyclic ring, default dense ternary secret,
discrete Gaussian error sampler and zero auxiliary or public key
exposure. Within a deployment there are 64 fresh symmetric samples
per input request under the same secret. Returned ciphertexts are
public computations of those samples. They add no separately sampled
RLWE rows or KDM encryption of the secret powers. Take the ordinary
decisional-RLWE game with the specified same-secret error and mask
laws across samples. The coefficientwise map from the higher modulus
to its divisor sends a uniform pair to a uniform pair. It sends
`(a, −a·s+e)` to the identical law at the lower modulus. A distinguisher
at the lower modulus therefore induces one at the higher modulus by
projecting its inputs. The implication is from hardness of the larger
standard modulus game to hardness of the smaller one. Concrete attack
costs remain open, the applications use their own public plaintext
encodings, and CI uses a separate ring assumption. The game keeps
decryption and decoded-output feedback private to the client. The
new two-prime standard CKKS basis has different primes, so the exact
divisibility argument applies to the prefix control only. Equal
serialization is a physical comparison.
[Realized ring, basis and samplers](../../benchmarks/batch-047-columns-prefix-followup-m1max.json) ·
[Standard and real ring constructions](https://eprint.iacr.org/2011/277) ·
[Real CKKS construction](https://eprint.iacr.org/2018/952)

Feature-column batching with square activations has a CryptoNets
precedent. The main contribution here is a measured exact BGV codec
and deployment of the two-stage keyless scalar circuit against
stronger approximate controls, plus the restricted centered-window
counterexample. The client-side projection and degree-four phase use
existing algebra. The two-prime CKKS results now settle the physical
footprint comparison at N=8,192 under the tested contract.
[CryptoNets](https://proceedings.mlr.press/v48/gilad-bachrach16.html) ·
[Pin and implementation](../../experiments/quantized/go.mod)

Screen N=4,096 as the next physical discriminator. Two input limbs
and one output limb would move 10,052,044 bytes at the same 512-query
width, a calculated saving of 49.94%. Check exact prime products and
use `log₂ Q ≤ 106` with P empty as an ordinary-ternary screening ceiling.
The existing deterministic BGV envelope still requires about 135.76
input bits at N=4,096, so correctness at the screened modulus needs
its own experiment. Both schemes can target the smaller degree. Keep
the unchanged extrema and uniform-input gates and tune a direct CKKS
control at the same degree before making a latency comparison. The
published ceiling describes an ordinary-LWE model and leaves concrete
security and cross-degree assumptions open. The current coefficientwise
modulus projection is a same-ring argument.
[Ordinary security guidance, Table 5.2](https://cic.iacr.org/p/1/4/26/pdf#page=12)

## Independent replay

I reran the pinned fixture and exact phase-bound replays, the focused
Go projection and encrypted correctness checks on macOS ARM64, and
the local raw-receipt arithmetic. Lean statements were inspected in
source. Timing, Lean kernel replay and nanoda are recorded separately
from this reviewer execution.

```sh
python3 -m experiments.two_stage_columns_fixture --archive .check/b040/optdigits.zip \
  --verify benchmarks/batch-047-columns-fixture.json
python3 -m experiments.two_stage_column_bounds
python3 -m experiments.two_stage_column_compare benchmarks/batch-047-columns-prefix-followup-m1max.json \
  | diff - benchmarks/batch-047-columns-prefix-comparison.json
python3 -m experiments.two_stage_column_compare benchmarks/batch-047-columns-equal-footprint-m1max.json \
  | diff - benchmarks/batch-047-columns-equal-footprint-comparison.json
(
  cd experiments/quantized
  GOMAXPROCS=1 GOGC=100 go test -mod=readonly -p=1 -count=1 \
    -run '^(TestBatch047ColumnRootProjection|TestBatch047ScalarColumnsSmall)$' -v
)
```
