# Batch 319 · The sized sparse CI profile qualifies at N8192

The B318-sized conjugate-invariant CKKS profile passes one transparent and
six fresh masked executions of the fixed classifier and live square. The
largest complex square error was **0.138739719987** against the strict
0.5 gate. All delivered integers agree on the 4,096 slots in every draw.
The measured tight frames total **33,708,128 B**. This qualifies a larger-ring
CI control for the same integer release contract as the retained BGV path.
[Frozen protocol](319-ci-n8192-native-spec.md) ·
[Native raw](../../benchmarks/batch-319-ci-n8192-native-raw.json.gz) ·
[Exact replay](../../benchmarks/batch-319-ci-n8192-native-replay.json)

The native basis is `[288230376150630401, 557057, 709405579511070721,
17592186175489, 12230197249]` in that order. The request uses full Q, two
ordinary divisions remove the last and penultimate limbs, ten original
degree-four scores return at Q1, and the degree-eight square remains at
Q2 without another rescale. The sparse chart uses LogSlots 12 and gap 2
inside the whole N8192 ciphertext. The replay reconstructs the two-scale
cascade from input `27 * 2^37`, the rounded centers and the frame descriptor
exactly. Both actual public encodings passed the `3Q/8` coefficient guards
before key generation. P and the evaluation-key bank are empty. The
completed receipt exposes approximately 213.8966 bits of Q on the full
request. [B318 sizing](318-ci-sized-square-prime-scout.md) ·
[B314 security scope](../reviews/batch-314-security-source-audit.md)

| Draw | Maximum complex contrast error | Maximum complex square error | Square wraps |
| --- | ---: | ---: | ---: |
| Transparent mixed | 1.00901e−7 | 0.00198618 | 0 |
| Warmup 0 | 1.01862e−5 | 0.13873972 | 0 |
| Warmup 1 | 1.54216e−5 | 0.09832849 | 0 |
| Mixed 0 | 8.70253e−6 | 0.08526487 | 0 |
| Mixed 1 | 1.27523e−5 | 0.05821421 | 0 |
| Mixed 2 | 8.32759e−6 | 0.04775113 | 0 |
| Mixed 3 | 1.56443e−5 | 0.04491523 | 0 |

The exact integer replay lifts each centered contrast phase into the
degree-16384 negacyclic ring, squares there, subtracts the encoded center
and reduces modulo the declared three-limb basis. All 57,344 native return
coefficients match. Every source and result slot is independently decoded
from its even coefficients using the sparse Galois order and an all-slot
FFT cross-check with a binary64, coefficient-norm-scaled regression
budget. The actual error gates use the exact squared magnitudes of the
archived binary64 values, with no FFT tolerance in those decisions. The
Go receipt checks all 819,200 retained score words per draw and reports
no hidden, live-score or projected-score refusal. It archives worst
witnesses for those predecessors and full slot arrays for the contrast and
square.

The six masked draws each have nonzero odd phase coefficients in the
contrast and returned square. The sparse decoder reads only the even
coefficients. If `u = u_even + u_odd`, the even part of `u²` is
`u_even² + u_odd²`. An independent integer evaluation of the second term
checks this split and bounds its decoded contribution by `4.762e−10` on
these draws using the even-coefficient ℓ₁ norm. The maximum difference
between the reported square and squaring the actual decoded contrast is
`1.352e−7`. The recorded final error is dominated by the contrast already
present before the tensor on these samples. The transparent case has zero
odd support. These observations give no uniform bound on new encrypted
phases or guarantees for an arbitrary live consumer.

| Tight frame | Actual B319 bytes |
| --- | ---: |
| Sixty-four input ciphertexts | 28,442,656 |
| Ten projected scores | 3,993,632 |
| Live degree-eight square | 1,271,840 |
| Total | 33,708,128 |

The complete total matches B318's modeled bytes. The B316 retained BGV
control used 23,563,360 B for the same 4,096 useful queries and integer
release shape. The two cryptographic profiles have different moduli and
rings. The next matched-workload CPU comparison should keep the same
fresh-client setup and three physical frames, and qualify performance
under the chosen ordinary-LWE and release scope. This batch measures no
latency or concrete security. [B316 retained BGV](316-bgv-sized-keep.md)

## Preflight and reproduction

The first attempt at `6ec342163bdf3eb24b1b6c9404003633f53487ec` stopped in
the clear CRT diagnostic before key generation. Its `[]*big.Int` destinations
had been allocated as a slice of nil pointers. The retry allocates the
destination integers once and reuses them across clear columns. The
frozen numerical gates, scales, fixtures and ciphertext paths are unchanged.
[Incomplete record](../../benchmarks/batch-319-ci-n8192-native-preflight-incomplete.json) ·
[Preflight log](../../benchmarks/batch-319-ci-n8192-native-preflight.log)

The complete run used `d62d4ade7044e0ab5fcc31decb37b36ed00f23d8`,
Go 1.25.2 and Darwin arm64 with GOMAXPROCS=1, GOGC=100 and
GOMEMLIMIT=3000MiB. The original binary SHA-256 is
`473b280aebdd3992f3f95e669bc3fafb7cbddb55e6ff9bc5180a3b5476a098e0`.
Uncompressed complete and incomplete raw SHA-256 are respectively
`24fb8c59fccf9ad68445c831608b5a4edc3de53d807b80fbad0f08579d4430e3`
and `6d9cb92609ca74a5bef09f5d9889dd6d1176f59a6ceec33fb0d13fbb4ab4ade0`.
The archived phases are trusted diagnostics for fixed public fixtures and
discarded client keys. The masked draws use fresh entropy on reproduction.
[Native completion log](../../benchmarks/batch-319-ci-n8192-native.log)

```sh
python3.12 -B -S -m experiments.replay_b319_ci_n8192 --verify
```

To run a new correctness qualification, use an isolated checkout at the
compiled revision and an unused output path.

```sh
check=$(mktemp -d "$PWD/.check/b319.XXXXXX")
revision=$(git rev-parse HEAD)
test "$revision" = d62d4ade7044e0ab5fcc31decb37b36ed00f23d8
python3.12 -B tools/research_resources.py run --owner b319-native-ci \
  --kind verification --cpu 1 --ram-mib 3400 --scratch-path "$check" -- \
  bash -euo pipefail -c 'go -C experiments/quantized test -mod=readonly -c -p=1 -o "$1/quantized.test" .
cd experiments/quantized
env GOMAXPROCS=1 GOGC=100 GOMEMLIMIT=3000MiB MOLLU_B319_SOURCE="$2" MOLLU_B319_OUT="$1/native.json" \
  "$1/quantized.test" -test.v -test.count=1 -test.run "^TestBatch319CINativeN8192$"' bash "$check" "$revision"
```
