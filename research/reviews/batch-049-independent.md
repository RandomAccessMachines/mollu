# Batch 049 independent compact transport review

Compact words close the Batch 048 serialized size gap for the tested
profiles. BGV, standard CKKS and real CI-CKKS each serialize 10,027,072
bytes per 512-query workload under that format. Under tight packing,
BGV serializes 8,303,680 bytes and either CKKS profile serializes
8,431,680 bytes. The original 4,195,328-byte native-format gap is now
a 128,000-byte response difference in the tight comparison. BGV's
complete diagnostic time remains lower against both CKKS profiles
under both formats, including BGV tight against the faster CKKS
word format. All accuracy gates pass.
[Frozen protocol](../batches/049-compact-column-transport.md) ·
[Raw timing and lengths](../../benchmarks/batch-049-column-transport-m1max.json)

## Geometry and exact round trip

Every arm has degree N=4,096, 512 queries, 64 degree-one request
ciphertexts, and ten degree-four one-limb replies. The BGV ordered
Q list is `[9007199254429697, 9007199254364161]`, with widths 53 and
53. Both CKKS profiles use `[288230376150876161, 8273921, 33538049]`,
with widths 58, 23 and 25. Both have an empty P basis. These are
the same numerical and array contracts as the corresponding
Batch 048 arms. Complete comparisons pair the same clear inputs
with independently sampled encryption for each arm. Format round
trips on one fixed ciphertext establish bit identity separately.
[Parameter source](../../benchmarks/batch-048-half-ring-comparison-m1max.json) ·
[Frame and pipeline construction](../../experiments/quantized/two_stage_transport_test.go)

The word format writes two 64-bit cells per request coefficient
position and one per reply position. CKKS combines its last two
request residues as `a + 2^23·b`. Both request shapes have 524,288
coefficient positions across the two ciphertext components. In the
tight format both carry exactly 106 bits per request position, or
6,946,816 payload bytes. The 204,800 reply positions each take 53
bits in BGV or 58 in CKKS. The five-bit difference gives exactly
128,000 bytes. Each complete request and reply has one 32-byte
fingerprint. Exact emitted lengths match these calculations.

| Format and profile | Request bytes | Reply bytes | Total bytes |
| --- | ---: | ---: | ---: |
| Words, all | 8,388,640 | 1,638,432 | 10,027,072 |
| Tight, BGV | 6,946,848 | 1,356,832 | 8,303,680 |
| Tight, standard or CI CKKS | 6,946,848 | 1,484,832 | 8,431,680 |

[Emitted byte evidence](../../benchmarks/batch-049-column-transport-comparison.json)

The public fingerprint covers schema and format, ring type and NTT
root, degree, ciphertext count, active level, exact ordered Q,
metadata and the frozen model hash. Counts, degree and level
distinguish request and reply. The decoder checks the exact length
before reading the header and rejects residues at or above the
active prime. In the paired word the shifted second residue includes
every higher bit, so a nonzero unused high bit also fails its bound.
Tight blocks end on a full word for the declared N. A straddling
field therefore has a following word inside its own limb block.
Opened polynomial arrays are newly allocated. The Go test checks
coefficient and metadata equality and array independence, and
compares both layers with the untransported computation on the same
encryption. It covers truncation, modified fingerprints, out-of-range
residues and incorrect metadata.
[Frame validation and encrypted round-trip test](../../experiments/quantized/two_stage_transport_test.go)

The fingerprint establishes compatibility with a public local plan.
The sender's codec must supply the originating ring and key context.
For example, shape-compatible standard and CI arrays have no intrinsic
origin identifier in Lattigo's ciphertext object. Code that chose the
wrong public frame could label those arrays with its chosen context.
Authentication of a peer, key ownership and payload integrity remain
outside this codec. All loaded matrices are expanded to the ordinary
native NTT arrays before the server or client performs arithmetic.
[Public-plan fingerprint and native array reconstruction](../../experiments/quantized/two_stage_transport_test.go)

`field_after_split` proves the natural-number recovery identity.
Write `x = x % M + M·(x/M)`. Since `R` divides `M`, division by
`R` splits over that addition. The conditions `a < R` and `v < D`
then give recovery modulo `D`. In the Go setting `M=2^64`,
and `R` and `D` are powers of two. The low and spilled parts occupy
disjoint bits after shifting, while the final width mask removes
the trailing bits. The writer's equality case flushes when a
field exactly fills a word, and the reader loads the next word
only for a genuine crossing. The theorem establishes arithmetic
under the frozen hypotheses. Machine-word operations, canonical
checks, full frame structure and coefficient-array correspondence
receive separate executable evidence.
[Lean theorem and crossing witness](../../Mollu/PackedTransport.lean) ·
[Go word boundaries](../../experiments/quantized/two_stage_transport_test.go)

## Diagnostic comparison

I checked the fixture and model hashes, every frame identity and
the six-treatment order. The six blocks cover every ordered
adjacency once and each pair appears first in three blocks. All
36 warmups and 72 timed evaluations meet the frozen gate. There
are two distinct 512-query observations at each arm and key block.
The six blocks are the independent units. The validation images
were used in earlier batches, with fresh independent keys and
masks here. Each complete time in the raw receipt equals the sum
of the measured stages. Measurements are diagnostic M1 Max,
Darwin ARM64, Go 1.25.2, `GOMAXPROCS=1` and `GOGC=100`, without an
eligible host reservation.
[Raw observations and stage clocks](../../benchmarks/batch-049-column-transport-m1max.json)

| Format | Profile | Complete median ms | Four frame stages median ms | Server stages median ms | Setup median ms | Max raw output error |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| Words | BGV | 29.227 | 3.859 | 12.447 | 11.935 | 0 |
| Words | Standard CKKS | 46.010 | 4.335 | 20.550 | 2.292 | 0.067571 |
| Words | Real CI-CKKS | 45.825 | 4.393 | 21.203 | 2.338 | 0.176414 |
| Tight | BGV | 30.377 | 5.274 | 12.255 | 12.697 | 0 |
| Tight | Standard CKKS | 48.525 | 6.948 | 20.569 | 2.352 | 0.051989 |
| Tight | Real CI-CKKS | 48.023 | 6.637 | 21.045 | 2.206 | 0.186333 |

[Reproduced medians and gate summaries](../../benchmarks/batch-049-column-transport-comparison.json)

| BGV format | CKKS comparison | Paired median ratio | Range of six key-block medians | Paired median difference ms | BGV serialized saving bytes |
| --- | --- | ---: | ---: | ---: | ---: |
| Words | Standard words | 0.631520 | 0.609289–0.644541 | −17.002 | 0 |
| Words | CI words | 0.636770 | 0.623441–0.648376 | −16.691 | 0 |
| Tight | Standard tight | 0.625503 | 0.614465–0.632516 | −18.181 | 128,000 |
| Tight | CI tight | 0.633598 | 0.628361–0.641710 | −17.519 | 128,000 |
| Tight | Standard words | 0.659925 | 0.648006–0.670557 | −15.675 | 1,723,392 |
| Tight | CI words | 0.664666 | 0.659618–0.670465 | −15.293 | 1,723,392 |

[Paired ratios and stage attribution](../../benchmarks/batch-049-column-transport-comparison.json)

All six contrasts meet the diagnostic latency target and favor BGV
in every key block. The word comparisons tie on bytes. Tight packing
reduces bytes in each family and adds local codec time, especially
in request unpacking. BGV tight remains faster than either measured
CKKS word path. The server reconstructs its full native ciphertext
arrays. Complete times include input
quantization and encryption, both pack and unpack directions, both
server layers, and rounded decryption and release. Key and frame
setup use a separate clock. Allocation counters include the extra
diagnostic hidden checks. Peak residency and physical network time
remain unmeasured.
[Measurement boundary](../../experiments/quantized/two_stage_columns_test.go) ·
[Raw allocation and timing data](../../benchmarks/batch-049-column-transport-m1max.json)

## Security, prior art and decision

The format restores the same coefficients and metadata to the same
ring at both endpoints. It preserves each profile's symmetric sample
law, empty auxiliary basis and zero evaluation-key exposure. BGV
and the standard CKKS control have the same dimension and nominal
samplers and different Q products. Standard and CI CKKS share Q
and have different rings. The ordinary screening and concrete
security qualifications from Batch 048 remain in force. The current
evidence covers physical size and diagnostic timing at those bases.
[Batch 048 sampler and security review](batch-048-independent.md)

Microsoft SEAL's ciphertext serialization already implements compact
bit packing. Grafting studies single-word composite NTT for actual
arithmetic. This run applies a canonical lossless transport to the
specific trained pipeline and measures the full cost of stronger
CKKS baselines. Its conclusions cover the tested fixed-word and
fixed-width bit formats. Other encodings and composite-modulus
arithmetic remain separate hypotheses. The native-format gap is
superseded by a word-format tie and a small tight-format response
difference, while the measured CPU ranking survives both format
changes. The BGV correctness evidence at these parameters is sampled.
[SEAL serialization](https://github.com/microsoft/SEAL/blob/main/native/examples/7_serialization.cpp) ·
[Grafting composite arithmetic](https://opencryptology.org/2024/1014/versions/20260428T172000Z.pdf#page=16)

## Replay

I independently recomputed shape, serialized bytes, balanced orders,
stage closure, accuracy gates and paired medians from the raw file.
The analysis replay matches the committed summary byte for byte.
The original experiment and separate verification records provide
the encrypted and kernel executions.

```sh
python3 -m experiments.two_stage_transport_compare \
  benchmarks/batch-049-column-transport-m1max.json \
  | diff - benchmarks/batch-049-column-transport-comparison.json
(
  cd experiments/quantized
  GOMAXPROCS=1 GOGC=100 go test -mod=readonly -p=1 -count=1 \
    -run '^TestBatch049ColumnTransport$' -v
)
```
