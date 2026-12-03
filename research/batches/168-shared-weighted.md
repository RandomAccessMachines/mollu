# Batch 168 · Shared-power P47 projection

The explicit shorter-prefix circuit passed the preserved B154 output
gate and beat the composed B154 control in all four fresh paired
diagnostic draws. It used 14.20% lower median paired process CPU and
21.15% less serialized evaluation-key data. Total online allocations
rose by 19.57%. The result covers the two-token encrypted attention
projection on the frozen fixture. [Frozen protocol](168-shared-weighted-spec.md)

## Exact plan and scale check

An exact rational replay expands the six odd degree-seven babies and
their T8, T16 and T32 products in the ordinary power basis. For every
head the resulting coefficients agree with the original dyadic P47.
Multiplication distributes over the low and high branches, allowing
the high branch to multiply by the value difference before the merge.
The data dependence allows that product to use a level concurrently
with the final low and giant operations. This is a check of exact
polynomial arithmetic. It leaves CKKS rounding, sampling and native
representation as separate obligations.
[Exact coefficient reconstruction](../../benchmarks/batch-168-shared-weighted-replay.json)

Generate T2, T3, T4, T5, T7, T8 and T16 once. The circuit shares
T1, T3, T5 and T7 across the six babies. For K=64, set the Q6 gap
scale so T16 on Q2 has scale S = q2/K². Scale a copy of its ring
coefficients and metadata by K. The scaled copy's square rescaled
by q2 yields T32 on Q1 with the same S. Each T8 pair evaluates both
coefficient combinations on Q3, multiplies, and rescales once.
The realized minimum coefficient-multiplier scale was about
`2^19.74934`. The separate deterministic codec check found a
maximum occupied output deviation of `3.29146e-6` due to the
actual encoded public coefficients, under its frozen `5e-5` gate.
The codec check uses ideal powers and omits native encryption and
rescale error. [Pilot and codec](../../benchmarks/batch-168-shared-weighted-pilot-raw.json)

The absolute complex pilot residuals after T16 and T32 were about
`5.38e-3` and `2.11e-2`. The high branch and weighted high
branch were below `8.59e-6` and `2.63e-6` on the same packet.
The observed low-polynomial residual was about `2.89e-4`.
These intermediate numbers use the original normalized gap as
reference and include upstream error. There is no claim of a
uniform bound for the low-scale giant powers. Both arms passed
the all-slot gap check and all 2,048 output component checks
in each warmup and packet. Retain the complex diagnostic when
changing the consumer, even if the projection gate passes.
[Native staged pilot](../../benchmarks/batch-168-shared-weighted-pilot-raw.json)

Sharing baby and giant powers, Chebyshev product-to-sum, and
lazy relinearization all have established precedents. The
result is a scale-aware workload-specific scheduling
improvement for the existing P47. [Paterson–Stockmeyer](https://doi.org/10.1137/0202007) ·
[Lazy BSGS for CKKS](https://eprint.iacr.org/2020/1549) ·
[Pinned Lattigo polynomial evaluator](https://github.com/tuneinsight/lattigo/blob/v6.2.0/circuits/common/polynomial/polynomial_evaluator.go)

## Native comparison

The exact same public Q/K/V fixture and disjoint warmup were
used in four AB/BA key blocks. Each block used a shared realized
dense secret and the same actual Q0 rotation keys. The two arms
sampled their own top-prefix keys and encryptions in their
respective cap geometry. CKKS used N=16,384 and the original
8,192 complex slots. Each composed Q/K input was at Q8 and
each value at Q1. The explicit arm used Q7 and Q2, respectively.
Both produced the same head-zero packing at Q0, degree one,
and scale `2^34`.
[Paired raw observations](../../benchmarks/batch-168-shared-weighted-comparison-raw.json)

| Complete encrypted projection | Composed B154 | Shared P47 |
| --- | ---: | ---: |
| Process CPU, marginal median | 241.069 ms | 206.968 ms |
| Wall, marginal median | 240.612 ms | 206.200 ms |
| Dot, marginal median process CPU | 75.326 ms | 61.514 ms |
| Tail, marginal median process CPU | 165.634 ms | 145.145 ms |
| Online allocation volume, marginal median | 56,799,428 B | 67,915,876 B |
| Ciphertext products including dot | 15 | 16 |
| Rescales | 16 | 15 |
| Explicit relinearizations | 3 | 4 |
| Public coefficient terms and rotations | 24 and 6 | 24 and 6 |
| Serialized evaluation keys | 81,795,910 B | 64,493,158 B |
| Evaluation-key coefficient payload | 81,788,928 B | 64,487,424 B |
| Serialized request | 8,128,470 B | 7,866,310 B |
| Serialized reply | 262,462 B | 262,462 B |
| Maximum occupied output component error | `2.97803e-4` | `2.98355e-4` |

The primary paired median CPU ratio was 0.857966854 and
the paired median absolute difference was −34.354 ms.
The two shared-first ratios were 0.856558 and 0.860533.
The two shared-second ratios were 0.847164 and 0.859376.
The paired wall median ratio was 0.856372214. Both portions
of the measured pipeline contributed. Their separately
computed paired median changes were −13.999 ms for the dot
and −20.716 ms for the tail. Four key draws supply four
paired experimental units. The pilot contributes only
accuracy and instrumentation evidence.
[Paired replay](../../benchmarks/batch-168-shared-weighted-replay.json)

The stock split from B167 had 21 ciphertext products and 22
rescales and lost to its fresh composed comparator. B168 has
16 and 15, respectively, with one additional integer scale
lift. B167 and B168 used separate timing windows. Treat the
within-B168 comparison as the performance evidence. The
smaller request saves one net residue limb across the five
ciphertexts. Payload and serialized key savings agree up to
format headers. Allocation volume includes all online
allocations and is separate from live key payload and from
resident memory. Peak RSS and total joint key security were
not established. [B167](167-weighted-value.md)

## Reproduction and continuation

The binary is bound to worker revision
`cdde27f05828b57a605fb71e850451f851bab8d0` and SHA-256
`d095e7b9d42662244272e237f3875d9d6af2f94a9d457528395df6d419f5056b`.
The native runs used macOS ARM64, Go 1.25.2 and Lattigo 6.2.0.
The paired campaign held exclusive cooperative lease
`bc368e3a-7cbb-4c44-ab3c-dcc19d5a668c` during Prune's
acknowledged 90-second hold. The driver did not bind a host
observer, so the comparison remains diagnostic. The online span
charges the dot, value combination, polynomial and head fold.
Preparation, serialization hashes and trusted decoding are
outside the timer.

```sh
uv run --no-project --python 3.12 --with-requirements requirements.txt \
  python -B -m experiments.replay_shared_weighted_projection \
  | diff - benchmarks/batch-168-shared-weighted-replay.json

lab="$PWD"
out="$(mktemp -d "$lab/.check/b168-repeat.XXXXXXXX")"
cd "$lab/experiments/quantized"
export GOMAXPROCS=2 GOGC=100 GOMEMLIMIT=2000MiB
python3 "$lab/tools/research_resources.py" run --owner b168-build --kind build \
  --cpu 2 --ram-mib 2048 --wait-seconds 90 -- go test -p=2 -c -o "$out/quantized.test"
MOLLU_B168_B089="$lab/benchmarks/batch-089-two-token-lut.json" \
MOLLU_B168_B132="$lab/benchmarks/batch-132-terminal-packed-attention-fixture.json" \
MOLLU_B168_FIXTURE="$lab/benchmarks/batch-154-projection-fixture.json" \
MOLLU_B168_MODE=pilot MOLLU_B168_RECEIPT="$out/pilot.json" \
  python3 "$lab/tools/research_resources.py" run --owner b168-pilot --kind experiment \
  --cpu 2 --ram-mib 4096 --wait-seconds 90 -- \
  "$out/quantized.test" -test.run '^TestBatch168SharedWeightedProjection$' -test.v -test.count=1
```

The same command with `diagnostic`, a fresh receipt path, and a
coordinated exclusive experiment window executes the four pairs.
Use a bound observer before drawing eligible timing conclusions.

The next candidate comparison should reserve six levels for the
existing residual and RMS successor in both arms. At that boundary,
the weighted projected ciphertext should already be at Q6 and
scale `2^34`. Keep head-zero packing at `lane + 256*f`
and measure the actual residual, fused paired variance, inverse
and normalized model outputs. Shift all projection levels and
provisioning caps together, preserve the consumed projection
prime order, and share the same RMS suffix and public data.
B168's terminal ciphertext has no levels for this successor.
[Projection fixture](../../benchmarks/batch-154-projection-fixture.json)
