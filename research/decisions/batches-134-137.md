# Batches 134–137 · Packed gate decision

Continue from `6dff150` on public Mollu `main`. All packets
use the pinned Stories260K two-token projected cut with
32 distinct queries, eight heads and 64 full features. The
public roster is shared within each recorded key block.
Ciphertexts and keys are fresh under each arm's profile.
The issuer has clear scalar gaps and projected unary values.
The terminal result is finite and must meet `1/2000` for
its declared scalar or complex output coordinates.

| Batch | Decision | Discriminating evidence |
| --- | --- | --- |
| 134 · Ordinary exact polynomial | Close the tested direct single-scale path | The 12-gap-bit and 16-coefficient-bit variant is the narrowest of six accurate variants. It passes at `2.97393e-4` but needs a common denominator `2^547` and 548 centered plaintext bits after all head cancellation. All nine 9–11 gap-bit profiles miss the accuracy gate. |
| 135 · Explicit feature panels | Retain the layout proof and defer the two-ciphertext release | It reuses the gate once, passes, and is 4.4115% faster than the strong native-real control in paired diagnostic CPU. It misses the 5% threshold and uses 1,049,546 more wire bytes per bank plus packet. |
| 136 · Factored BGV lookup | Reject both tested realized parameter profiles | The exact slot oracle passes. Native BGV fails at the weighted tensor before relin. Widening the two consumed Q primes restores the weighted output and moves the first failure to additive head gathering at Q0. |
| 137 · Paired complex CKKS | Adopt as the fastest measured control at this terminal cut | Four balanced blocks pass every declared output. The paired median is 9.4112% lower online CPU than native real, with identical native input, output and reusable-key serialization. |

The 548-bit result is an exact finite width for one fixed
family of dyadic polynomials and a common centered scale.
Redesigned approximants, multiple planes and paid recoders
remain open. Focused encoding and GCKKS
have precision/slot trade-offs. Mult2 has extra tensor
parts. The literature screen supplies no cheaper measured
replacement of this packed low-precision cut.
[Exact width](../../benchmarks/batch-134-integer-gate-width.json) · [Primary-source comparison](../literature.md#batches-134137-packed-arithmetic)

## Strongest accurate comparison

| 32-query arm | Online process CPU median | Input | Reply | Reusable bank |
| --- | ---: | ---: | ---: | ---: |
| B135 standard degree 32,768 | 378.095 ms | 5,768,250 B | 524,606 B | 40,896,382 B |
| B135 degree 16,384 query split | 367.412 ms | 5,769,332 B | 524,924 B | 20,449,150 B |
| B135 degree 16,384 feature split | 191.439 ms | 3,671,750 B | 524,924 B | 20,449,150 B |
| B137 native real degree 16,384 | 201.117 ms | 2,884,666 B | 262,462 B | 20,449,150 B |
| B137 paired complex degree 16,384 | **182.641 ms** | **2,884,666 B** | **262,462 B** | **20,449,150 B** |

Compare B137 only with its fresh native-real arm for the
paired inference. The four ratios are `0.90826, 0.89850,
0.90351, 0.91914`. The paired median difference is
`−18.9275 ms`. Median issue plus online CPU is 214.892 ms
versus 192.657 ms. The paired maximum scalar error is
`2.989e-4` and joint residual is `3.034e-4`. The native real
maximum complex residual rounds up to `3.008e-4`.
The 14 products, 12 relinearizations, 15 rescales and
three rotations are the same in both B137 arms. The
complex panel fuses two real operand contractions before
the head fold, with a smaller physical layout than B135 A.
The median allocated bytes are 99,734,700 versus 105,826,992
for native real. Peak memory and matched concrete security
are open. These are diagnostic times on local CPU. The
output has Q0 metadata and a later encrypted nonlinear
consumer needs a separately priced continuation.
[B135 raw](../../benchmarks/batch-135-feature-panels-raw.json) · [B137 raw](../../benchmarks/batch-137-complex-panel-control-raw.json) · [Replay](../../benchmarks/batches-135-137-packed-gate-replay.json)

## Mechanism isolated by BGV pilots

The same-bit compact field `t=3064823809` is adequate for
the nominal signed exact output, with all 16,384 slots
passing in the model. Go evaluates the lookup and cubic
coefficient duplication exactly in both profiles. With the
original rescaling primes, the weighted tensor already
misses all 16,384 slots in each packet. The peak measured
phase difference, multiplied by `t`, is 52.19 times the
half modulus for the occupied packet and 142.52 times for
the repeated warmup. Relinearization changes the recorded
peak phase difference by only one and seven phase units,
respectively. The wider Q1/Q2 profile has exact readout
through Q0 weight and mean. The head gather then raises
the Q0 phase magnitude from 1.644 M to 4.506 M in the
occupied packet. Its sufficient unscaled phase margin is
about 2.939 M coefficient units. The corresponding decoder
wrap follows from multiplication by `t` and centered reduction.
The public mask sees an already wrapped input.

The pilot key wire is 29,364,038 bytes before a 3,934,514 B
request and 262,462 B reply. Its 8,519,680 B of public
diagonal and mask coefficients are separate. The native
key bank alone exceeds the complete qualifying B137 wire.
No failed precision pilot contributes performance timings.
The initial ingestion mistakenly expected a full signed
table interval in B102. The archived table has only the
155 signed entries needed to reconstruct the complete
antiperiodic table, which the fixed loader checks explicitly.
The first rejection occurred during ingestion.
[Exact BGV oracle](../../benchmarks/batch-136-nibble-table-fold-exact.json) · [Original pilot](../../benchmarks/batch-136-nibble-table-fold-pilot.json) · [Wider pilot](../../benchmarks/batch-136-nibble-table-fold-wider-pilot.json)

## Exposure studied by the comparisons

Each arm uses fresh symmetric RLWE encryption and Lattigo's
default ternary secret with nonzero probability `2/3` and
default truncated Gaussian error. The CKKS bank exposes a
level-7 relinearization for `s²` under `s` and three level-0
Galois materials with target `σ⁻¹(s)` and payload `s`.
The BGV profiles expose a level-2 relinearization and 14
Galois materials over their recorded Q prefixes. Each has
one auxiliary prime. The exact exposed maximum products
have base-two logarithms about 328.413, 215 and 227,
respectively. Native real degree 16,384 works in the
conjugate-invariant subring with root order 65,536. Standard
complex degree 16,384 has root order 32,768. Equivalent
security for these rings and their related-key transcripts
remains open at the shared moduli.
[Pinned Lattigo key issuer](https://github.com/tuneinsight/lattigo/blob/v6.2.0/core/rlwe/keygenerator.go) · [Pinned default samplers](https://github.com/tuneinsight/lattigo/blob/v6.2.0/core/rlwe/security.go)

## Next decisive question

Recenter the exact B102 cubic in the bin that the issuer
already encodes. Quantize its coefficients and the right
operands on separate public scales. Check the complete
nominal-address Stories260K grid at `1/2000` and compute
the true signed modulus floor before another full-ring
BGV run. This changes both the weight size and the
plaintext modulus confronting the last head gather. The
candidate also needs a key schedule smaller than the direct
bank. The new powers require exact agreement with the
chosen bin. Keep the B137 control and its exact wire budget
fixed.

## Reproduction

Exact and archived replays from the root:

```sh
python3 -m experiments.stories_integer_gate_width --verify benchmarks/batch-134-integer-gate-width.json
python3 -m experiments.stories_nibble_table_fold --verify benchmarks/batch-136-nibble-table-fold-exact.json
python3 -m experiments.replay_packed_gate_cycle | diff - benchmarks/batches-135-137-packed-gate-replay.json
lake env lean experiments/ReferenceFeaturePanels.lean
lake env lean experiments/ReferenceNibbleSelection.lean
```

Prepare a native executable before measurement. Run the
following from `experiments/quantized`, with a fresh path for
every receipt. The two B136 tests intentionally exit 1 on
the archived exact failures.

```sh
mkdir -p ../../.check/packed-gate-cycle
GOMAXPROCS=2 go test -c -o ../../.check/packed-gate-cycle/quantized.test
export GOMAXPROCS=2 GOGC=100 GOMEMLIMIT=2000MiB
archive=../../benchmarks/batch-089-two-token-lut.json
fixture=../../benchmarks/batch-132-terminal-packed-attention-fixture.json
table=../../benchmarks/batch-102-categorical-cubic-fixture.json
out=../../.check/packed-gate-cycle
MOLLU_B135_B089=$archive MOLLU_B135_FIXTURE=$fixture MOLLU_B135_RECEIPT=$out/b135.json \
  "$out/quantized.test" -test.run '^TestBatch135FeaturePanels$' -test.count=1 -test.v
MOLLU_B136_B089=$archive MOLLU_B136_FIXTURE=$fixture MOLLU_B136_B102=$table \
  MOLLU_B136_MODE=pilot MOLLU_B136_RECEIPT=$out/b136.json \
  "$out/quantized.test" -test.run '^TestBatch136NibbleTableFold$' -test.count=1 -test.v
MOLLU_B136_B089=$archive MOLLU_B136_FIXTURE=$fixture MOLLU_B136_B102=$table \
  MOLLU_B136_MODE=wider-pilot MOLLU_B136_RECEIPT=$out/b136-wider.json \
  "$out/quantized.test" -test.run '^TestBatch136WiderPilot$' -test.count=1 -test.v
MOLLU_B137_B089=$archive MOLLU_B137_FIXTURE=$fixture MOLLU_B137_RECEIPT=$out/b137.json \
  "$out/quantized.test" -test.run '^TestBatch137ComplexPanelControl$' -test.count=1 -test.v
```

[Independent review](../reviews/batches-134-137-independent.md) · [Verification](../reviews/batches-134-137-verification.md) · [Current continuation](../continuation.md)
