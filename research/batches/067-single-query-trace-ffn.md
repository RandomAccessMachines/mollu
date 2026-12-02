# Batch 067 single-query contracted and slot-native FFNs

Frozen on 2026-12-03 KST at source base
`3ea12f979e5dfb26426fa98c73995342fa5c915f` before backend implementation.
Use the frozen degree-eight Stories260K fixture, public weights, and
separate private encryptions of normalized single-token inputs. Execute
both affine projections, the matched blocked polynomial, down
projection and encrypted real release. Encode and encrypt one input
ciphertext and release one output ciphertext with 64 real coordinates.
Carry the existing full-rank secret throughout.
[Batch 066 restrictions](066-single-convolution-ffn.md) · [Matched polynomial](056-matched-blocked-complex-ffn.md) · [Strong batch-32 comparison](061-real-ci-timing.md)

## Layout and matching controls

Let `N=16384`, `d=N/m`, `Y=X^m`, and use the
standard complex CKKS orbit of size `N/2`. The relative trace
averages rotations by multiples of `d/2`. Over the coefficient
algebra it selects exactly exponents divisible by m. For column slot
vectors `w_i`, let `F_i(Y)` be their canonical embedding in
the degree-d subring, at the operand scale. Compare

1. A one-query blocked complex E′ diagonal control. Use its minimal
   width-256 logical slot shape and the frozen blocked polynomial.
2. Two-shard repeated-slot control, m=64. Encrypt real feature
   `x_i` in all 128 slots of fiber block i. Two public
   coordinatewise products place `x_i w_i` in the blocks.
   Each is followed by the same six trace rotations at level five.
3. Two-shard coefficient contraction, m=64. Encrypt
   `C(X)=Σ_i x_i X^i`. Multiply by `Σ_i X^(−i) F_i(X^m)`
   then apply the same trace. The weight operand has the output
   embedding in its coefficient columns. Its grade-zero result is
   `Σ_i x_i F_i(Y)`. Indices 0–127 and 128–171 are separate
   shards. There is no ring switch or online FFT between projection
   and activation. The subring embedding counts 128 complex slots.
4. Compact repeated-slot control, m=32. Encrypt
   `z_i=x_i+i x_{i+32}` in its 256-slot block. Use two products
   with public matrices `W⁺=(W_L−iW_R)/2` and
   `conj(W⁻)`, with `W⁻=(W_L+iW_R)/2` and
   `W=W1/GateScale+i·ComplexStep·W3`. Rescale both products
   before conjugating the second at level five. Add the conjugated
   result to the first product before the five trace folds. This
   implements exactly `W⁺ z+W⁻ conj(z)`.
5. Compact coefficient contraction, m=32. Encode each z_i in
   `X^i` and `X^(i+N/2)`. The monomial `X^(N/2)`
   evaluates to i throughout the chosen orbit of powers of 5.
   Give the two public coefficient operands the same slot columns as
   in arm 4. The grade-zero projection commutes with conjugation.
   Use the same rescaling, conjugation and trace schedule as arm 4.

The coefficient orbit average keeps its grade-zero coefficients.
A repeated-slot product has only one explicit term in each fiber
block and needs the sum instead. Use the same power-of-two
rotate-and-add sum for arms 2–5. Divide the public coefficient
operands by m at preparation, and leave the repeated-slot operands
at unit weight scale in the slot domain. This places the normalization
in public data and charges no modular inverse at runtime.

Arms 2–3 yield two independent nonlinear shards. Arm 1 and the
compact arms retain one shard. The compact arms need one earlier
conjugation. The two-shard paths add their down maps at
the common pre-rescale scale before the late conjugation, rescale and
64-slot collapse. Each output has the same 64 coordinates repeated in
all four positions of its width-256 logical slot orbit. Respect level
and scale through these retags. A tag selecting a smaller logical
orbit never changes the ring or the secret. Remove unused identity
keys and charge the maximum cap of each consuming operation.

Coefficient inner products occur in Cheetah §3.2. HELiKs covers
input-aligned clear matrix operands and rotate-and-sum. CKKS canonical
embedding and complex two-real packing are established. Compare the
two representations at equal trace layout and also compare each
variant to the best qualifying native CKKS control. The two-product
real-linear split is a schedule under established operations.
[CKKS](https://eprint.iacr.org/2016/421) · [Cheetah §3.2](https://eprint.iacr.org/2022/207.pdf#page=6) · [HELiKs](https://escholarship.org/uc/item/30q2b7x0) · [nGraph-HE2 §3.1](https://eprint.iacr.org/2019/947.pdf)

## Qualification and timing

Use N=16,384, the exact same ordered seven Q primes and single P as
Batch 061, and scale 2^34. Top input level is six. All normalized
projections reach level five at the default scale. All arms run the
archived blocked activation and final real projection at level one.
The level-zero output must be NTT degree one, non-Montgomery, batched,
and have scale 2^34. Check all 256 declared complex words against
the 64 repeated clear results, with maximum magnitude error 5e-4 and
no non-finite value. Use the held-out original-model gate of 5%
aggregate relative error and 15% worst-row relative error. Sample
the full physical slot orbit at the projection on qualification
rows, with absolute error at most 5e-4 relative to the expected
repeated, padded complex gates. Keep trusted diagnostics outside the
timed span.

Use the first sixteen calibration rows and the first sixteen held-out
rows for qualification. Keep timing data disjoint. In each of ten
timing blocks use two input rows sequentially from held-out positions
16 through 35. Use the first ten fixture warmup indices outside both
qualification and timing rows, one per block. Each block
draws a fresh full-ring secret shared by the arms within that block.
Gadget randomness is fresh for each provisioned bank. Use arm order
above, rotate it by the block pair index and reverse every second
block. This balances relative order and positions. One worker uses
GOMAXPROCS=1 and GOGC=100. Inspect other project activity, record a
process bracket and preserve any interference. Without cooperative
reservation the campaign remains diagnostic.

Measure complete latency from client encoding to extraction of all
real outputs, including both native transport codecs. Separately
record the linear projection, nonlinear circuit, down map, key
generation, prepared operands, resident coefficient model, allocation
and process peak through both phases. The output and request frames
are sized from the actual serialized ciphertexts. The normative
comparator for a new coefficient-layout win is the best qualifying
native CKKS arm, including the compact repeated-slot control. A
useful gain requires 5% smaller paired whole-workload median with
at least eight of ten favorable key blocks and a material key or
wire saving without increasing the other. A faster compact schedule
versus E′ is separately attributable to the real-linear layout.
Measured setup remains separately reported. Key count does not
determine security equivalence.

Stop on an accuracy failure and preserve the first disagreeing
stage. Retain only qualified paths in cost statements. This is one
pretrained nonlinear block with client-owned normalized input and
encrypted output, excluding attention, autoregressive state and a
full model. It is a matched deployment comparison without a joint
related-key security claim.

## Reproduction

The fixture capture and transfer commands are those of Batch 054.
This is the early-rescale campaign. Fresh masks and errors can
change the first failing row. The archived command stopped in
qualification, so the timing phase was never launched.
[Capture instructions](../decisions/batch-054.md#replay) · [Recorded result](../decisions/batch-067.md)

~~~sh
mkdir -p .check/b067
(cd experiments/quantized && GOMAXPROCS=2 go test -mod=readonly \
  -p=1 -c -o ../../.check/b067/quantized.test)
export MOLLU_B067_SOURCE_REVISION="$(git rev-parse HEAD)"
export MOLLU_B067_SOURCE_SHA256="$(cd experiments/quantized && cat \
  stories_ffn_single_query_test.go stories_ffn_single_query_campaign_test.go \
  stories_ffn_ckks_test.go stories_ffn_blocked_eight_test.go \
  stories_ffn_real_ci_test.go circuit_ckks_test.go go.mod go.sum \
  | shasum -a 256 | cut -d' ' -f1)"
export MOLLU_B067_EXECUTION_ID="$(uuidgen)"
export MOLLU_STORIES_FFN_FIXTURE="$PWD/.check/b054/encrypted-fixture.json"
export MOLLU_SINGLE_QUERY_MODE=qualification
export MOLLU_SINGLE_QUERY_RECEIPT="$PWD/.check/b067/$MOLLU_B067_EXECUTION_ID.json"
GOMAXPROCS=1 GOGC=100 .check/b067/quantized.test \
  -test.v -test.run '^TestBatch067StoriesSingleQuery$'
~~~
