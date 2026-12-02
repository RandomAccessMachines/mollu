# Batch 049 the CPU advantage survives compact ciphertext transport

For 512 queries at ring degree 4,096, tight-packed BGV completes
both trained nonlinear stages in **30.38 ms**, including request
and reply packing, unpacking, and client release. The passing
standard and real CKKS controls take **48.52 and 48.02 ms**.
Paired median gains are **37.45% and 36.64%**. All six independent
key-block medians favor BGV, and every output gate passes. Tight
packing leaves a **128,000-byte** difference (1.52%) against either
CKKS arm. Every arm has an empty evaluation bank.
[Frozen protocol](../batches/049-compact-column-transport.md) ·
[Raw CPU and frame receipt](../../benchmarks/batch-049-column-transport-m1max.json) ·
[Independent review](../reviews/batch-049-independent.md)

## Stronger wire controls

The compact-word format combines the 23-bit and 25-bit CKKS
input residues. Both schemes use exactly two machine words
per input position and one per output position. Both directions
carry a single 32-byte public-plan fingerprint. The compact-word
experiment ties at **10,027,072 bytes** per complete request
and reply. Accordingly, the 29.45% advantage from native
ciphertext serialization is format-specific.

Tight bit packing uses exactly 106 bits per request position
in both schemes. BGV's single response prime uses 53 bits
and the two CKKS controls each use 58. Request sizes tie at
6,946,848 bytes. Actual response sizes are 1,356,832 and
1,484,832 bytes. The remaining difference comes entirely from
these chosen response primes.
[Deterministic replay](../../benchmarks/batch-049-column-transport-comparison.json)

| Format and scheme | Complete median | Evaluator median | Pack/unpack median | Request + reply |
| --- | ---: | ---: | ---: | ---: |
| Words, BGV | 29.23 ms | 12.45 ms | 3.86 ms | 10,027,072 B |
| Words, standard CKKS | 46.01 ms | 20.55 ms | 4.33 ms | 10,027,072 B |
| Words, real CKKS | 45.83 ms | 21.20 ms | 4.39 ms | 10,027,072 B |
| Tight, BGV | 30.38 ms | 12.26 ms | 5.27 ms | 8,303,680 B |
| Tight, standard CKKS | 48.52 ms | 20.57 ms | 6.95 ms | 8,431,680 B |
| Tight, real CKKS | 48.02 ms | 21.05 ms | 6.64 ms | 8,431,680 B |

The joint sampled latency-and-byte criterion passes with BGV's
tight format against both CKKS formats. Tight BGV also has a
33.53% lower paired median than the faster compact-word CKKS
control, with 1,723,392 fewer bytes. Compact-word BGV is the
fastest choice under a latency-only objective and ties the same
format on bytes. Six independent key blocks contribute two fixed
512-query observations per arm and have separate extrema
warmups. All 36 warmups and 72 timed outcomes pass. The inputs
are the same fixed validation images used in Batch 048, encrypted
under fresh keys. The macOS CPU host was shared. Timing is
diagnostic, and the frame was passed in-process.

Complete time includes input preparation and encryption, both
transport boundaries, evaluation and release. Setup, trusted
hidden checks, and network wall time are separate. Median tight
setup times are 12.70 ms for BGV and 2.35 / 2.21 ms for standard /
real CKKS. Adding measured setup to the two warm observations
per block yields paired ratios 0.737 / 0.748. Those sums account
for preparation costs under the two-request reuse policy.
The tight sample loop including diagnostic checks consumes
30.94 / 53.30 / 50.90 ms median process CPU per observation and
allocates 33.83 / 48.52 / 46.06 MB. These are allocator churn
figures. Peak resident memory remains open.

## Correspondence and scope

Both codecs reconstruct each active NTT word at its original
limb and position with fresh backing arrays. The negotiation
fingerprint binds the frame to a fixed public plan, including
role, basis, level, scale and representation. It is a
compatibility identifier. User/key authentication and
ciphertext authenticity belong to a separate protocol.

The Go check compares original coefficients and metadata for
actual encrypted request and reply arrays. It evaluates both
stages on the restored and original requests under the same
realized encryption and checks identical output arrays. It
also rejects truncated or incompatible frames, out-of-range
residues, and set padding bits in word groups. Lean verifies
the natural-number separation and finite-word extraction for
a field crossing a word boundary. The backend evidence checks
Go's concrete shifts, frame lengths and representation
contracts separately.
[Go codec and boundary check](../../experiments/quantized/two_stage_transport_test.go) ·
[Lean split proofs](../../Mollu/PackedTransport.lean)

The numerical and security conditions remain those of Batch 048.
The strongest passing CKKS arms here use the same ring degree
and similar total moduli and ordinary screening values.
Their ordered prime chains differ from BGV, and CI uses a
different ring. Precision is sampled for the narrow BGV profile.
A bijective packet representation leaves the underlying
ciphertext data and evaluation-key exposure as in the original
comparison.

Bit packing is implemented in SEAL. Composite-word NTT
precedents concern arithmetic as well as representation.
Here decoding restores the native arithmetic basis before
evaluation. The contribution is a scoped full-workload cost
comparison with both stronger transport formats. Keep it as
one concrete workload win. Transfer to a pretrained gated
feed-forward block is the next test of its range.
[SEAL serialization example](https://github.com/microsoft/SEAL/blob/61cc4c779e4fac2ef13f8d3daab716298d345e2e/native/examples/7_serialization.cpp) ·
[Grafting Appendix A.2.1](https://opencryptology.org/2024/1014/versions/20260428T172000Z.pdf#page=16)

## Verification

On macOS ARM64, `tools/verify.sh` passed with Lean 4.29.1,
Python 3.12.10, NumPy 2.3.5 and Go 1.25.2. It replayed the
registered theorem interfaces, checked the axiom inventory and
ran the repository Python and Go suites. The standalone nanoda
run checked 32,122 declarations. A separate full-geometry Go run
verified bit identity across requests and evaluated replies.

## Reproduction

```sh
python3 -m experiments.two_stage_transport_compare \
  | diff - benchmarks/batch-049-column-transport-comparison.json
mkdir -p .check/replay-b049
(cd experiments/quantized &&
  GOMAXPROCS=2 go test -mod=readonly -p=1 -c -o ../../.check/replay-b049/quantized.test &&
  MOLLU_COLUMNS_049_BITWISE=1 ../../.check/replay-b049/quantized.test \
    -test.v -test.run '^TestBatch049ColumnTransport$' &&
  GOMAXPROCS=1 GOGC=100 \
    MOLLU_COLUMNS_049_COMPARE="$PWD/../../.check/replay-b049/compact.json" \
    ../../.check/replay-b049/quantized.test -test.v -test.run '^TestBatch049CompactColumnComparison$')
```
