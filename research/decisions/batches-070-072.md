# Batches 070–072 ordinary-slot FFN with paired row folding

Batch 072 keeps ordinary CKKS slot addresses at both ends of the
pretrained single-query Stories260K feed-forward block. In the paired
CPU campaign it reduced median server time by 22.03% and serialized
evaluation-key bytes by 40.04% against diagonal E′. All 20 paired times
and all ten independent key-block medians favored it. Both arms used
the same initial ciphertext within a pair, the same seven Q primes and
one P prime at N = 16,384, the same degree-eight activation, and a
degree-one ordinary 256-slot result at level zero and scale 2^34.
[Frozen specification](../batches/072-odd-stride-ordinary-output.md) · [Raw qualification](../../benchmarks/batch-072-odd-stride-ffn-qualification.json) · [Raw timings](../../benchmarks/batch-072-odd-stride-ffn-m1max.json) · [Independent review](../reviews/batch-072-independent.md) · [Local verification](../reviews/batches-070-072-verification.md)

| Comparison | Server medians control / candidate | Paired server ratio (range) | Through-release ratio | Evaluation-key bytes control / candidate |
| --- | ---: | ---: | ---: | ---: |
| 070 Diagonal E′ / even stride 32 at striped release | 215.301 / 173.853 ms | 0.807240 (0.762846–0.825553) | 0.808461 | 231,756,414 / 134,755,974 |
| 072 Diagonal E′ / odd stride 33 at ordinary release | 211.814 / 165.377 ms | 0.779729 (0.762926–0.787930) | 0.779976 | 231,756,414 / 138,951,110 |

Both comparisons transmit 2,097,884 bytes. The even-stride arm charges
its larger client decode. The two timed campaigns ran independently on
an Apple M1 Max with sampled system activity and no cooperative
reservation. Treat both as diagnostic and compare each arm with its
own paired control. Their process peaks include both key banks and
shared buffers. Per-arm resident memory remains unmeasured.
[Batch 070 replay](../../benchmarks/batch-070-inherited-ffn-replay.json) · [Batch 072 replay](../../benchmarks/batch-072-odd-stride-ffn-replay.json) · [Process bracket](../../benchmarks/batch-072-odd-stride-ffn-process.json)

## Why the layout changed

Batch 070 folds two columns of public weights in a single nonlinearity.
Alternating the two weight planes by row preserves each length-64 dot
at its stride-32 anchor. The down multiplication reads only anchors
in the exact model. Observed non-anchor gate values reached 0.8051.
This cheaper endpoint has a different slot address for
63 of the 64 output features. Keep it as a diagnostic staged control.
[Batch 070 specification](../batches/070-inherited-striped-ffn.md) · [Independent review](../reviews/batch-070-independent.md)

Batch 071 tried a direct scatter and a factored two-mask scatter after
the even-stride down map with one shared rescale. Across the frozen
13-scale roster, the calibration-selected splits missed the 5e-4
absolute complex gate on held-out rows at 0.00732 and 0.01940. A
full-scale down map followed by an ideal scatter gave 1.89e-7 on those
rows. This isolates sampled public-operand quantization and propagated
off-anchor leakage. Both splits were rejected at the public screen.
For the exact even-stride input, projecting onto
period 64 retains only the two occupied residue classes. Because this
projection commutes with any linear rotation-and-add circuit, any
ordinary-period result of such a circuit on that layout has rank at
most two in the features.
[Batch 071 scale roster and failure](../batches/071-ordinary-striped-return-screen.md) · [Raw screen](../../benchmarks/batch-071-striped-return-screen.json)

Batch 072 moves anchors one slot apart from that even geometry.
The same two products plus six rotations recover the gate at positions
`33*j`. Feature `k` is written by W2 at an anchor with residue `k`
modulo 64. The seven level-zero sums then collect all W2 groups into
the ordinary vector without a second plaintext product. The width-16
logical-offset calculation reuses double hoisting for 15 nonidentity
babies and seven giants. The pinned stock split on the physical
offsets requires 128 W2 rotations. The best checked stock power-of-two
split requires 126. These are structural counts on the odd geometry,
while the timed comparator is the strong ordinary diagonal E′ path
with its own layout and cap inventory.
[Batch 072 public screen](../../benchmarks/batch-072-odd-stride-screen.json) · [Backend](../../experiments/quantized/stories_ffn_odd_stride_test.go)

## Matched encrypted result

The projection median fell from 125.146 to 83.653 ms. The down median,
including the seven folds and excluding late real extraction, fell
from 47.543 to 42.481 ms. Activation medians were 36.599 and 36.514 ms.
The paired server median difference was −46.657 ms. The candidate
first and candidate second strata had paired ratios 0.778955 and
0.780187. The timed comparison gives 51,773,440 prepared coefficient
bytes versus 117,047,296, and 16,298,864 median allocated bytes per
sample versus 31,516,224. These are coefficient storage and transient
allocation counters with distinct scopes, in addition to serialized
key measurements. Single-run plan preparation took 207.389 ms for
odd stride and 45.720 ms for diagonal E′. Median key generation took
247.216 and 404.946 ms respectively. The server time excludes both
setup costs.

The same clear polynomial and output gate applied to both arms.
Qualification separately checks the complete projection phase and all
physical output slots, and the odd-stride arm also checks its ordinary
short decode. The largest candidate qualification output error is
1.342e-4. The largest timed ordinary-tag output error is 1.568e-4, with
aggregate original-model relative error 0.6690%. The input is freshly
encrypted to represent the inherited representation. Predecessor
noise and execution, any subsequent refresh, and a complete model
session remain open. Each arm exposes a different related-key bank,
which requires a separate joint security analysis.
[Plan and measurements](../../benchmarks/batch-072-odd-stride-ffn-replay.json)

Lean checks the stride-32 paired anchor identity, the expansion of
the ideal doubling fold into a full shift sum, and the stride-33
destinations modulo 64. These results have exact algebraic scope.
The backend bridge comes from exact independent integer tests,
coefficient and key-inventory checks, and sampled encrypted outputs.
[Anchor proof](../../Mollu/StripedAffine.lean) · [Residue proofs](../../Mollu/ResidueFold.lean)

Keep odd stride as the strongest ordinary single-query CKKS control
for this cut. Its contribution is the placement and output reduction
that make the fast paired projection composable at the slot boundary.
Row folding, fixed-step BSGS and CKKS are established. Literature
priority remains open. The next test is to start
with actual ciphertext from the preceding encrypted model operation
and retain the residual through the next ordinary-slot consumer at a
matched level budget. With `d` features and `h` hidden rows this
single-shard geometry requires `ceil(h/d)·d·(d/2+1) ≤ N/2`.
Wider models may require distinct sharding and a separate comparison.
[Prior art](../literature.md) · [Continuation](../continuation.md)

## Reproduction

Use the pinned [fixture preparation](../batches/067-single-query-trace-ffn.md#reproduction)
and run qualification and timing with the same binary for each batch.
The wrapper prints the fresh run directory before starting the child.

~~~sh
mkdir -p .check/b070 .check/b072
(cd experiments/quantized && GOMAXPROCS=2 go test -mod=readonly -p=1 -c -o ../../.check/b070/quantized.test)
(cd experiments/quantized && GOMAXPROCS=2 go test -mod=readonly -p=1 -c -o ../../.check/b072/quantized.test)
python3 -m experiments.run_stories_ffn_inherited 070 qualification
python3 -m experiments.run_stories_ffn_inherited 072 qualification
python3 -m experiments.run_stories_ffn_inherited 070 timing --qualification "$B070_QUALIFICATION"
python3 -m experiments.run_stories_ffn_inherited 072 timing --qualification "$B072_QUALIFICATION"
python3 -m experiments.stories_ffn_inherited_replay --batch 070 --check-current-sources \
  | diff - benchmarks/batch-070-inherited-ffn-replay.json
python3 -m experiments.stories_ffn_inherited_replay --batch 072 --check-current-sources \
  | diff - benchmarks/batch-072-odd-stride-ffn-replay.json
~~~
