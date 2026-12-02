# Batch 048 half-degree BGV beats tuned CKKS on the native ciphertext format

At degree 4,096 and 512 queries, the exact two-prime BGV
path returns all ten scores and takes **25.20 ms** median
complete time. The passing three-prime standard and real CKKS
controls take 41.75 and 41.54 ms at the same degree. BGV has
**40.00% and 39.33% lower paired medians**, with every key block
favoring BGV. Its 10,052,044 native serialized ciphertext bytes are
**29.45% below** either same-degree CKKS control. All banks are
empty. Timing is diagnostic. The byte difference comes from a
single extra CKKS input limb and can be removed in principle by
packing the two small residues into one word. The compact
transport's whole-workload cost remains unmeasured.
[Frozen protocol](../batches/048-half-degree-columns.md) ·
[Comparison receipt](../../benchmarks/batch-048-half-ring-comparison-m1max.json) ·
[Paired replay](../../benchmarks/batch-048-half-ring-comparison.json)

## Feasibility and controls

The 106-bit BGV pilot passes the hidden and output gates.
The 104-bit version recovers the hidden words and fails the
final scores with a maximum raw error of 537,064. Standard
CKKS with the BGV primes and no drop passes the archived images
and fails the extrema. At an explicitly asymmetrical two-prime
basis, the early drop retains a single limb and matches BGV's
wire size. Both standard and real two-prime early-drop controls
fail the final gate, with worst raw errors 75.94 and 347.25.
Those profiles have nominal centered plaintext headroom, so a
range-only feasibility model is insufficient.

The stronger CKKS profiles in both rings start with primes
288,230,376,150,876,161, 8,273,921 and 33,538,049. They drop
33,538,049 at the hidden boundary and 8,273,921 at the release
boundary. Both beat the earlier three-to-two controls on actual
wire size and pass the sampled gates. This is the selected
same-degree comparator. The retained Batch 047 standard
two-prime control at degree 8,192 also passes.
[Initial pilot](../../benchmarks/batch-048-half-ring-pilot-m1max.json) ·
[Stronger pilot](../../benchmarks/batch-048-half-ring-stronger-pilot-m1max.json)

| Arm | Complete median | Online median | Setup median | Native request + reply | Max raw score error |
| --- | ---: | ---: | ---: | ---: | ---: |
| BGV-106, degree 4096 | 25.20 ms | 12.37 ms | 11.80 ms | 10,052,044 B | 0 |
| Standard CKKS-106, degree 4096 | 41.75 ms | 20.59 ms | 2.05 ms | 14,247,372 B | 0.05540 |
| Real CI-CKKS-106, degree 4096 | 41.54 ms | 21.25 ms | 2.01 ms | 14,247,372 B | 0.19048 |
| Standard CKKS-120, degree 8192 | 57.28 ms | 29.40 ms | 1.69 ms | 20,079,052 B | 0.17744 |

Four independent key blocks use ABDC, BCAD, CDBA, DACB and two
512-query observations per arm. The images come from the fixed
validation groups used in Batch 047, disjoint from the Batch 048
pilot. Every observation and extrema warmup passes. Complete
time includes quantization, encryption, both evaluated nonlinear
layers and release of every original logit. The setup and
trusted hidden check are separate. The sample loop, which
includes the diagnostic decode, allocates about 15.39 MB for
BGV, 25.68 MB for standard CKKS at the same degree, and
23.17 MB for same-degree CI. Actual serialization/deserialization
time and network time are outside these spans. The wider-degree
comparison has different security assumptions.

## Security, proofs and remaining conditions

All three smaller-ring arms have the same symmetric sample count
of 64 per request, dense ternary secret, discrete Gaussian error
with nominal standard deviation 3.2 and bound 19.2, and no
auxiliary basis. BGV's exact ordered product is strictly below
2^106, as is the stronger CKKS product with log2 near 105.9794.
The standard arms give the same reported classical bit estimates
in the local coarse ordinary-LWE screen, with the sample cap at
2N. This supplies
comparable ordinary screening evidence. The moduli are different
and the CI arm uses another ring. Conditional equivalence or a
concrete security level would require further analysis.
[Independent review](../reviews/batch-048-independent.md)

The two normalized Lean identities from Batch 047 apply at
either degree, with the same quotient and error-bearing
coefficient premises. The smaller degree retains the exact sparse
embedding and root-fiber interface. The full-support worst-case
coefficient bound exceeds the 106-bit screen. Exact decoded
scores in this batch are empirical. Physical storage uses
actual arrays and serializer sizes. No additional evaluation
key bank or secret power sample is published.

## Compact-transport challenge

The 23-bit and 25-bit CKKS residues can share one unsigned word.
For canonical residues `a,b`, use `a + 2^23*b` for transport.
Masking and shifting recover the exact original pair. Each
characteristic lies within its allocated bits. The exact
oracle checks the boundary grid and 128 finite samples and
also checks the distinct CRT mapping into their 48-bit product.
Keeping the same header size and grouping all 64 input
ciphertexts would remove 4,195,328 bytes and tie BGV at
10,052,044 B. Thus the native-wire saving is format-specific.

Grafting already considers single-word composite NTT in
RNS-CKKS. The immediate next discriminator is cheaper than
changing the arithmetic backend. Implement a canonical shared
compact transport, charge packing and unpacking on both paths,
and check whether the complete time advantage survives. This
directly tests the stronger baseline suggested by the
same-basis word evidence.
[Exact transport projection](../../benchmarks/batch-048-half-ring-transport-check.json) ·
[Grafting Appendix A.2.1](https://opencryptology.org/2024/1014/versions/20260428T172000Z.pdf#page=16)

## Reproduction

```sh
python3 -m experiments.two_stage_column_compare benchmarks/batch-048-half-ring-comparison-m1max.json \
  | diff - benchmarks/batch-048-half-ring-comparison.json
python3 -m experiments.two_stage_half_ring_wire \
  | diff - benchmarks/batch-048-half-ring-transport-check.json
mkdir -p .check/replay-b048
(cd experiments/quantized &&
  GOMAXPROCS=2 go test -mod=readonly -p=1 -c -o ../../.check/replay-b048/quantized.test &&
  GOMAXPROCS=1 GOGC=100 \
    MOLLU_COLUMNS_048_ARMS=bgv-n4096-106-drop,std-n4096-two-drops,ci-n4096-two-drops,std-120-s25p58-drop-sparse \
    MOLLU_COLUMNS_048_COMPARE="$PWD/../../.check/replay-b048/compare.json" \
    ../../.check/replay-b048/quantized.test -test.v -test.run '^TestBatch048HalfRingComparison$')
```

For the early feasibility path use `TestBatch048HalfRingPilot`
with `MOLLU_COLUMNS_048_PILOT` set to a new receipt path. Add
`MOLLU_COLUMNS_048_STRONGER=1` for the separately frozen tougher
control search.

On macOS ARM64, `LEAN_NUM_THREADS=2 tools/verify.sh` passed
with Lean 4.29.1, Python 3.12.10 and Go 1.25.2. The check
includes both Go suites, 66 Python tests and exact replay
of these comparison and transport receipts. The pinned
`tools/check-independent.sh` run checked 32,120 declarations
without error. The existing Lean interfaces match.
