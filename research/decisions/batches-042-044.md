# Batches 042–044 remove rotations from a trained terminal classifier

Centered coefficient BGV meets the uniform bounded-error contract
for one trained quadratic classifier with one ciphertext prime.
The matched two-prime coefficient CKKS control meets the same
contract. After optimizing both recipient decoders, BGV used
49.9% fewer serialized ciphertext bytes and 55.0% less paired
median time through rounded release. At equal one-prime width
under a sampled accuracy policy, their wire sizes are equal and
the paired total times are close. The measured advantage is
specific to this uniform precision contract and terminal graph.
[Uniform receipt](../../benchmarks/batch-044-uniform-selected-m1max.json) ·
[Equal-width receipt](../../benchmarks/batch-044-sampled-q56-m1max.json)

## Strengthen the CKKS comparator

Batch 042 interleaves features, class pairs and queries so the six
rotation keys are reusable across the four measured widths.
The layouts need 1, 1, 2 and 3 outputs rather than five at widths
1, 8, 16 and 32. Both schemes compute the same graph with the same
5,506,630-byte bank. The one-query striped CKKS median was 9.660 ms
online. Striped BGV showed no consistent online gain at equal
wire size. Both paths benefit from the packing.
[Batch 042 protocol and timings](../batches/042-class-stripes.md)

Batch 043 uses coefficients whose doubled exponents identify
their squares. Edge 31 vanishes in all ten trained rows. Replace
its difference with pixel 32, so one encrypted 64-word polynomial
still represents every input. Prepare the linear score weights
as signed suffix sums. Public convolutions place the ten scores
at declared coefficients. A factorization of the degree-two
components agrees with the stock evaluator bit for bit, uses
neither rotations nor relinearization and requires zero evaluation
key bytes. CKKS can use the same layout and factorization. Its
4096-degree two-limb online median was 119.5 μs versus 117.6 μs
for BGV. The serialization of both retained 525,338 bytes per
query. This is a shared layout improvement over the measured
striped comparator under different parameter and release profiles.
[Frozen coefficient circuit](../batches/043-coefficient-quadratic.md) ·
[N4096 raw](../../benchmarks/batch-043-coefficient-n4096-m1max.json) ·
[N8192 raw](../../benchmarks/batch-043-coefficient-n8192-m1max.json)

The exact replay checks all 4,096 pairs of progression words and
all 52 stored images at each geometry. Keeping stride 10 at N=4096
breaks the no-wrap condition and changes the first image's class-0
score from 3,268 to 748. The unused coefficients also impede a
second nonlinear layer. At legal stride 5 the first image's centered
class-0 score is 1,766. Squaring the full output polynomial returns
2,009,904,042 at coefficient zero in place of 3,118,756. A later
nonlinear layer needs a separate projection, representation change
or a different layout. [Exact replay](../../benchmarks/batch-043-coefficient-exact.json)

## Isolate the signed-lift failure

The stock BGV path failed all six one-prime arms. CKKS passed five
of the six one-prime arms plus both two-prime controls. The profiled
BGV and CKKS tensors agree exactly with their factored implementations.
The BGV precision loss starts in the public coefficient encoding.
For example, the stock public mask lifts −5 as 65,532.
The two words represent the same residue modulo 65,537 but can
have very different effects on the coefficient error. Replacing only
public lifts recovered every score on all 132 paired original
ciphertexts for Q52, Q56 and Q60. Fully centered input and masks also
recovered every score. The largest measured fresh signed noise
coefficient was 15. Its published bound of 19 comes from the
clipped sampler and ties the proof to this profile.
[Profile screen](../../benchmarks/batch-043-coefficient-profiles-m1max.json) ·
[Same-cipher isolation](../../benchmarks/batch-044-lift-isolation-m1max.json)

## Establish the uniform precision comparison

The BGV arm makes the total the tenth coordinate, as in Batch 041,
and uses T=40,961 so that its exact transmitted words can be lifted
separately. The two output groups use exact spectral norm upper
bounds 116 and 100 for the edge convolutions. Given fresh
coefficient noise in [−19,19], an integer upper bound on the
twice-centered phase is 575,568,640,098,175,452. Actual Q is
576,460,752,303,415,297. This yields an exact conditional correctness
certificate for that profile and integer coefficient backend.

CKKS uses the original score coordinates to avoid amplifying error
when recovering class 9. The same norm method certifies the 0.25
raw-word error gate at input scale `2^26`. Its realized Q primes
are 17,179,926,529 and 17,179,967,489, whose product is
295,150,579,231,628,615,681. The sufficient centering threshold is
191,558,017,411,797,311,488. The per-group absolute error bounds
are below 0.214 before floating conversion. The computed bound
rejects the next narrower screened two-prime geometry within this
circuit and norm model.

An explicit admissible ±19 vector makes the named one-prime Q60
CKKS path at scale `2^22` miss the gate with error 0.685926. It
returns the wrong rounded score. The independent exact model
certifies a scoped family of one-prime failures for this layout
and guarded dyadic scales. The Go replay independently matches
the integer phase at the declared target on Q60. Both BGV at Q59
and CKKS at the two-prime profile pass with that same constructed
coefficient error. This is a worst-case error witness. The earlier
one-prime CKKS samples remain valid for their sampled policy.
[Exact integer certificate](../../benchmarks/batch-044-uniform-coefficient-precision.json) ·
[Witness replay](../../benchmarks/batch-044-coefficient-witness.txt)

| Diagnostic comparison | BGV / CKKS median online | Paired online ratio | BGV / CKKS median complete | Paired complete ratio | BGV / CKKS wire bytes |
| --- | ---: | ---: | ---: | ---: | ---: |
| Uniform, selected decoder | 60.0 / 142.4 μs | 0.489 | 325.4 / 752.4 μs | 0.450 | 263,130 / 525,338 |
| Sampled, equal Q56, selected decoder | 61.8 / 52.9 μs | 1.056 | 353.9 / 340.5 μs | 0.993 | 263,130 / 263,130 |

All four independent key-block medians favor BGV on both measured
time intervals in the uniform row. The paired complete ratios
range from 0.305 to 0.825 across 32 observations. The online range
is 0.244–2.028. The equal-width complete ratio ranges from
0.650 to 1.341. Sampled output passes all gates in both comparisons.
The uniform selected loop used median process CPU of 376.3 μs
versus 852.9 μs per query and median allocation of 416,355 B versus
813,268 B per query. These loop measurements include correctness
and serialization outside the time spans. Wire bytes are actual
input and full output serialization. They give no live residency
or peak memory claim. Both arms use zero evaluation key bytes.

Measurements used Go 1.25.2 on an Apple M1 Max, macOS ARM64,
GOMAXPROCS=1 and GOGC=100. Each row contains four independent
key blocks with ABBA order and eight paired images per block.
Client layout, encode, encrypt, server evaluation, decryption,
decoding and rounding contribute to complete time. Timers exclude
preparation and actual network transport. The stock decoder had
a larger observed gap because its two-prime path reconstructs the
entire coefficient array. Both arms of the selected comparison
do a full inverse NTT and reconstruct only the five released
coefficients per group. The selected comparison supersedes the
stock decoder as a baseline. All host timings are diagnostic.
Median setup in the selected uniform run was 3.318 ms for BGV
and 0.821 ms for CKKS, including temporary evaluator state,
secret generation and public mask preparation. Adding setup
to the first timed query favors CKKS in this accounting. With
the observed setup spread over each block's eight timed queries,
the median block total divided by eight was 0.735 ms for BGV
and 0.853 ms for CKKS. Warmups are outside this accounting.
[Stock-decoder receipt](../../benchmarks/batch-044-uniform-stock-m1max.json) ·
[Independent review](../reviews/batches-042-044.md)

## Scope and next decision

Lean verifies the midpoint and modular-target isolation lemmas.
Exact replay checks the concrete layout, range arithmetic, spectral
bound and witness. Go checks coefficient correspondence and runs
the constructed and sampled phases. A full backend refinement
remains open. The release assumes one requester owns its input and
knows the public model. There are no public or evaluation keys.
It uses ordinary symmetric RLWE confidentiality conditional on
the chosen parameter laws. As a limited ordinary-LWE screen,
the lab's primal model returns classical attack-cost logs 255.46
for BGV and 217.51 for CKKS with N=4096, IID uniform ternary
secret, nominal noise deviation 3.2 and a cap of nine ring
samples counted as 36,864 scalar rows. Its dual estimates are
291.17 and 242.10. These estimates ignore ring correlations.
Concrete security and a security-matched speed ranking remain
open, as do circuit privacy, malicious decryption and selective
release.

The experiment establishes a useful one-prime alternative for a
specific uniform terminal inference contract. It leaves general
cheaper and faster encrypted AI inference unresolved. For a next
nonterminal test, put the coefficient contraction axis in an
extension over a base-ring secret. A coefficient projection then
commutes with phase evaluation and may remove the currently
demonstrated second-square obstruction without an evaluation
key. Price the extension occupancy, independent sample exposure,
projected noise and subsequent nonlinear layer against packed
CKKS before treating the terminal result as reusable architecture.

## Reproduction

```sh
python3 -m experiments.coefficient_digits | diff - benchmarks/batch-043-coefficient-exact.json
python3 -m experiments.coefficient_precision | diff - benchmarks/batch-044-uniform-coefficient-precision.json
python3 - <<'PY'
import json, math
from pathlib import Path
from experiments.lattice_security_audit import primal_usvp, dual_attack
precision = json.loads(Path('benchmarks/batch-044-uniform-coefficient-precision.json').read_bytes())
for q in (precision['bgv']['selected_q'], precision['ckks']['q_product']):
    args = (4096, math.log2(q), 3.2, math.sqrt(2/3), 9*4096)
    print(q, primal_usvp(*args), dual_attack(*args))
PY
mkdir -p .check/replay-b044
(cd experiments/quantized &&
  GOGC=100 GOMAXPROCS=1 go test -mod=readonly -p=1 -count=1 -v -run '^TestBatch044CoefficientPrecisionWitness$' &&
  GOGC=100 GOMAXPROCS=1 MOLLU_COEFFICIENT_044_ISOLATION="$PWD/../../.check/replay-b044/isolation.json" \
    go test -mod=readonly -p=1 -count=1 -v -run '^TestBatch044SignedLiftIsolation$' &&
  for profile in selected sampled-56; do
    GOGC=100 GOMAXPROCS=1 MOLLU_COEFFICIENT_044_DECODER="$profile" \
      MOLLU_COEFFICIENT_044_TIMING="$PWD/../../.check/replay-b044/$profile.json" \
      go test -mod=readonly -p=1 -count=1 -v -run '^TestBatch044UniformCoefficientTiming$' || exit
  done)
```
