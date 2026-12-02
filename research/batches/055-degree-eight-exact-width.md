# Batch 055 degree-eight exact width

Freeze on 2026-12-03 KST at `b41113b` before reading the
Batch 054 held-out feature or output bytes. Use the archived
degree-eight even Chebyshev interpolant from Batch 052 with the
original `g/2` term. Keep the complete pretrained layer-zero
FFN and its 64 outputs before the residual. All three projections
operate on the submitted input. The release contract uses the
original model's 5% aggregate and 15% worst-row relative limits.
[Archived interpolants](../../benchmarks/batch-052-stories-ffn-transfer.json)

## Calibration and exact replay

Use only the original four Batch 050 calibration contexts to
select coefficients, scales and output centers. Preserve the
Batch 051 projection grid and method. The scales are
`{16,32,64,128}` for inputs, `{32,64,128,256,512}` for W1,
and `{128,256,512,1024}` shared by W3 and W2. For each triple,
use the first dyadic activation denominator that keeps the
leading term nonzero and passes 4% aggregate and 12% worst row.
Credit exact fixed divisors and per-output contents to both
ordinary integer powers and central factorials. Select the
minimum exact centered calibration width per basis with the
existing grid order as the tie-break. Produce a calibration
receipt independent of fresh data, then apply these choices and
centers to every Batch 054 held-out position. Report the original
model gate separately from modular recovery.
[Exact-basis comparison rule](051-complex-step-ffn.md#candidate-and-controls) ·
[Previous derivation and review](../reviews/batch-051-independent.md)

Find distinct batching primes strictly below the first ordered
ciphertext prime of the packed-factored control. Exclude all its
Q and P primes. Require the inverses used by the recorded
coefficient and output-content lowering. Search from the largest
prime candidate down, with batching order twice the physical
degree. Compare the minimum prime count on calibration and on
the full 512 positions with calibration-fixed centers. Verify
that the calibration-sized CRT reconstructs precisely those
words inside its centered interval. Report the exact width, the
maximum-distance witness and any observed wraps. The larger
CRT product calculated with held-out widths is an offline
capacity result.

## Transport and stop rule

Require a degree-one input and output per independent
plaintext-prime lane for this direct release design. Count
the coefficient bytes for the equal-order full workload at
`N=16384` and an optimistic smaller-ring BGV packing at
`N=8192` using both BGV rows. Keep the same total workload
shape of 256 padded features and 32 input positions. Give the
smaller ring the same ordered prefix when the primes support
it. Keep exact Q and P visible. Also record the deliberately
optimistic single-limb endpoint bound. Match native array
storage to native array storage and strict coefficient bit
packing to strict packing.

For the rescaled route, find an explicit nonzero degree-nine
coefficient on a one-coordinate input ray for every active
CRT prime. The conditional depth bound applies to evaluating
that whole modular polynomial with ring arithmetic and
one limb drop per serial multiplication. Include five input
limbs and one output limb in this lower bound. Omit key,
projection and arithmetic costs to favor the integer design.
Record a lower bound even if the true modulus or security
requirements would force a larger ring. This calculation
excludes scale-invariant unrescaled tensoring, cross-lane
packing outside the per-prime design, and transport using a
different compression model.

Use Batch 053's fastest qualifying real-output control as the
predeclared reference for cost. Audit the matching degree-eight
control if a finished receipt is available. Stop the
rescaled direct-release experiment when fidelity fails, the
calibration lanes wrap, or the applicable transport lower
bound already exceeds the reference. A qualifying result
would justify a separate encrypted noise and runtime trial.
[Observed CKKS basis, layout and traffic](../../benchmarks/batch-053-stories-ffn-prefix-m1max.json)

## Results

Both bases selected input, W1 and shared W3/W2 scales
`32,64,128`. Their selected centers and integer programs
were locked before the new trace was opened. Each had 55
grid triples that met the calibration reserve.

| Locked basis | Held-out aggregate | Held-out worst row | Exact centered width | Minimum lanes at the reference q0 |
| --- | ---: | ---: | ---: | ---: |
| Integer powers | 3.6850% | 14.7551% | 125 bits | 3 |
| Central factorials | 3.6768% | 14.3502% | 115 bits | 3 |

Both pass the full 256-position gate, with the worst error
at held-out row 69. The 247-position subset with unseen
Batch 050 feature vectors also passes. The largest frozen
center distance in both arms occurs at calibration row 3,
output coordinate 51. The full-cohort required widths are
28556968935361721866319217387431529235 and
27872944611470220518644996847955385. The calibration-sized
three-prime field programs match exact integer recovery at
every coordinate across all 512 positions.

At the recorded q0 of 140737488486401, two distinct plaintext
primes have insufficient product even for central factorials.
Every sampled lane at either modeled degree has a nonzero
degree-nine coefficient from input coordinate 0 to output
coordinate 0. They also have an explicit nonzero order-eight
alias of the coefficient of `z^9` in the antiderivative
projection. This second coefficient uses `U^9` and is checked
separately from the degree-nine coefficient of the gated
polynomial. The rescaled direct-release route needs at least
three sets of five input and one output limbs. At optimistic
`N=8192` that totals 2,359,296 native coefficient bytes and
1,443,840 strict coefficient-packed bytes. The measured real
CKKS control at `N=16384` uses 2,097,884 native wire bytes and
its matched strict coefficient packing is 1,245,184 bytes
before metadata. Stop this rescaled direct-release route at
the reference basis. The byte calculations are optimistic
endpoint bounds. Ciphertext noise, keys and throughput require
their own evidence.

The faster degree-eight blocked real control from Batch 054
uses the same seven Q primes, P, and observed 2,097,884-byte
wire volume as the predeclared degree-ten factored control.
The exact-capacity disposition applies to that closer
comparator as well.
[Measured degree-eight control](../../benchmarks/batch-054-stories-ffn-degree-eight-m1max.json)

Central factorials change the two-lane capacity threshold
under a larger plaintext ceiling. At optimistic `N=8192`, the
minimum qualifying pair has larger prime
166951923054542849 for central factorials and
5343872091973435393 for integer powers. Their bit lengths
are 58 and 63. The first ordered ciphertext prime must strictly
exceed the larger plaintext prime. This is a concrete test
target for a different two-lane geometry. The new basis,
its noise budget and its security would all need verification.
[Locked programs, width witnesses and exact primes](../../benchmarks/batch-055-stories-ffn-exact-width.json)

## Replay

Use the original Batch 050 capture and the Batch 054 fresh
capture. The exact lock stores the original calibration
manifest SHA and the public weight SHA. A recaptured set of
binary tensors can use the original manifest from the
`capture` field in the archived Batch 050 receipt, serialized
with sorted keys, indent two and a trailing newline. The
loader checks the recorded hashes of both binary files.

```sh
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1
mkdir -p .check/b055
python3 -m experiments.stories_ffn_exact_width calibrate \
  .check/b050/stories260k-ffn-trace.json > .check/b055/exact-width-calibration.json
python3 -m experiments.stories_ffn_exact_width evaluate \
  .check/b055/exact-width-calibration.json .check/b050/stories260k-ffn-trace.json \
  .check/b054/fresh/stories260k-ffn-trace.json research/fixtures/stories260k-ffn-054-prompts.json \
  > .check/b055/exact-width-replay.json
diff -u benchmarks/batch-055-stories-ffn-exact-width.json .check/b055/exact-width-replay.json
```

The recorded environment is Python 3.12.10 with NumPy 2.3.5.
[Batch 050 capture](../decisions/batch-050.md#reproduction-and-decision) ·
[Batch 054 frozen cohort](054-fresh-degree-eight-ffn.md)
