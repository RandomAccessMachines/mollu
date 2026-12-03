# Decisions from Batches 118–122

The guarded cubic remains an exact encrypted cut with
client-prepared powers. Replacing its first power with
the tested server gadgets does not qualify the workload.
Removing the constant Trace from the value layout does not
resolve the inherited phase error either.

| Batch | Decision |
| --- | --- |
| [118](../batches/118-server-gap-gadgets.md) | Keep the two exact fresh controls. Reject the single-source dyadic and redundant replacements on the guarded even contract. The quotient chart also wraps on four packets. |
| [119](../batches/119-gap-row-noise-isolation.md) | A fresh wide digit ties the independently converted wide digit's 16/20 pass count. Both fail the same two large gaps in each draw. The fresh redundant pair passes 20/20 including noncanonical carries. Neither server rotation bank qualifies it after correcting the chart. |
| [120](../batches/120-trace-noise-placement.md) | With the same quotient accumulator, fine Trace cuts the median weighted injected residual by 15.3×. It recovers the final constant in 11/20 cases and the full even output in zero. Stop tuning the staged Trace for this consumer. |
| [121](../batches/121-extractor-targets.md) | Lean proves that every same-ring extractor represented by a sum of fixed multipliers and odd automorphisms on all input monomials has the full Trace factor. At even rank 1,024 the constant must be divisible by 1,024 in the stated 2-adic coefficient model. |
| [122](../batches/122-strided-value-screen.md) | Stride separation can select gate times value without constant extraction. Even with an exact transfer and value operand, the retained phases miss the application gate in four of six packets per variant. Defer the phase-direct ring-raise prototype. |

The largest reusable key union in the measured fine Trace
deployment was 336,396,840 bytes. Its local CPU median was
291.170 ms per head including the quotient and original
lookup. The independent short-LWE and three GLWE ingress
rows, the still prepared square and cube, and the absent
value product keep it distinct from the complete 2.710 s
packed CKKS cut. The sampled error and the open joint key
transcript already preclude a matched speed or security claim.

The next candidate should change the error domain before
multiplying by values. Test balanced narrow table digits
transported into a small odd plaintext field, followed by
one real encrypted multiplication by its quantized gap.
Keep the original direct transport and fresh native BGV
copies as controls. Score the first useful arithmetic noise
margin before choosing any CRT width or full workload.
[Native bridge reference](../batches/108-torus-residue-bridge.md) ·
[Independent review](../reviews/batches-118-122-independent.md) ·
[Verification](../reviews/batches-118-122-verification.md) · [Continuation](../continuation.md)

## Reproduction

The raw encrypted experiments ran serially on Apple M1 Max,
macOS 27.2.1 arm64, with Go 1.25.2 and the pinned `tfhe-go`.
They use two fresh independent draws per batch and public
deterministic probe rosters. No cooperative exclusive window
was held. The archived source and executable hashes are
checked against the measured local artifacts.

```sh
mkdir -p .check/reproduce-server-gap
(cd experiments/quantized && GOMAXPROCS=2 go test -mod=readonly -p=1 -c \
  -o ../../.check/reproduce-server-gap/quantized.test)
while read -r batch test; do
  (cd experiments/quantized && env GOMAXPROCS=2 GOGC=100 GOMEMLIMIT=2000MiB \
    "MOLLU_B${batch}_FIXTURE=../../benchmarks/batch-102-categorical-cubic-fixture.json" \
    "MOLLU_B${batch}_RECEIPT=../../.check/reproduce-server-gap/${batch}.json" \
    ../../.check/reproduce-server-gap/quantized.test -test.run "^${test}$" -test.count=1 -test.v) || exit
  python3 -m experiments.stories_server_gap "$batch" \
    --raw ".check/reproduce-server-gap/${batch}.json" \
    --binary .check/reproduce-server-gap/quantized.test || exit
done <<'ROSTER'
118 TestBatch118ServerGap
119 TestBatch119GapRowIsolation
120 TestBatch120TraceNoisePlacement
ROSTER
python3 -m experiments.stories_strided_value | diff - benchmarks/batch-122-strided-value.json
```

The fresh runs draw different ciphertext material. The
repository gate replays the original artifacts, separately
from fresh encrypted qualification of the research fixtures.
