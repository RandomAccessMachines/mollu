# Batch 102 public rounding on the two-digit encrypted cubic

Frozen on 2026-12-03 KST at `1b6d2f2` before drawing the new
keys. Keep the degree-1,024 rank-one, two-digit direct cubic
lookup, the 820-dimensional short LWE key, and the exact
four coefficient tables from Batch 097. Compare three ways of
choosing the coarse address on the very same encrypted packets
using the same blind-rotation bank. The bank, tail, target
table, coefficient evaluation and signed decoding remain fixed
for the three modes in each draw.
[Previous address failure](100-cubic-fresh-masks.md) ·
[Mean compensation and late rounding](https://doi.org/10.46586/tches.v2026.i1.82-104)

The first mode uses exact integer nearest component switching
with upward ties. The second uses the same mask rounding and
subtracts the summed public expected mask error before rounding
the LWE body. For the plus-sign convention each block has
five equally likely choices including the zero state. The
third mode chooses the minimum centered squared error over
public common-threshold cuts of the four fractional mask
coordinates, with the zero state fixed at zero. Ties choose
the earliest candidate in descending threshold order. Both
compensated modes use the same exact body rule.
For the fixed coarse step (D=2^{53}), the centered squared
error score is proportional to (5sum E_i^2-(sum E_i)^2),
where (E_i) is the scaled remainder. Flipping one coordinate
from floor to ceiling changes the score by
(D(2(5E_i-sum E_j)+4D)). Compare those score increments
as signed integers without multiplying two large words.
[Pinned block sampler](https://github.com/sp301415/tfhe-go/blob/1aaad14d98de/math/csprng/binary_sampler.go)

Use four fresh key draws and the holdout stated by Batch 099.
The nine model pairs are the archived extremal pair
`(259,421)` and eight distinct PCG64 pairs sampled outside
Batch 094 with seed `0xB099`. Include the same 22 public
boundary probes. Each packet runs all three modes and the
first mode advances cyclically with both probe index and key
draw. Parameters and holds are selected before the fresh
campaign. Record source, table, key and packet fingerprints.

The continuation gate for each method is a whole-cohort maximum
address displacement of ten coarse steps, four independent
fixed lane caps from Batch 099, and sampled feature error at
most `5e-4` on every output. Record all failure reasons. A method
that clears the sampled gate may advance to a priced bridge.
Compare the adaptive method against mean compensation on
conditional variance, fresh address deviations, sampled phase
errors and local rounding cost. A smaller conditional variance
need not reduce an individual deviation or its tail probability
in this finite cohort.
[Exact held-out gate](099-cubic-joint-noise.md)

Report rounding time separately and include it in the measured
local lookup evaluation. All timings remain diagnostic without
an exclusive reservation. The trusted harness records only
signed phase and integer lift carry summaries for the
synthetic public probes. It omits source masks and secret words.
The sampled carries will inform a reverse bridge prototype.
The phase-accuracy and storage claims here exclude both
bridges and security equivalence.

## Outcome

The holdout uses 376 fresh masked packets across four key
draws. All 1,128 paired evaluations complete and every sampled
model feature meets its numeric threshold. The same realized
packet and bank feed each mode. There are no duplicates with
the previous archived packet or bank fingerprints.

| Rounding mode | RMS displacement | Maximum per draw | Addresses outside ±10 | Lane cap exceedances | Peak feature error |
| --- | ---: | --- | ---: | ---: | ---: |
| Nearest | 3.9201 | 9, 13, 10, 8 | 2 | 4 | `3.9681e-5` |
| Fixed mean | 3.4901 | 8, 12, 8, 9 | 1 | 5 | `9.4490e-5` |
| Adaptive cut | 2.9742 | 9, 7, 7, 8 | 0 | 1 | `7.4052e-5` |

Adaptive RMS is about 14.8% lower than fixed mean in this paired
cohort. Median public rounding is about 9.4 µs per head, compared
with 5.8 µs for fixed mean and 0.83 µs for nearest. The entire
lookup takes tens of milliseconds online with the same bank.
These measurements are descriptive. The fixed lane cap still
fails. In draw one the sample `model:59:218:5` exceeds the
lane-one cap by 7.33%. The gate therefore admits none of the
three modes. This distinction preserves the evidence that
adaptive rounding improves the selected-address behavior.
[Paired replay](../../benchmarks/batch-102-categorical-cubic-replay.json)

The centered lift of each sampled output is the signed phase
plus an integral multiple of the torus modulus. Only that
integer and signed phase are archived. For adaptive rounding
the observed carries extend from −14 to 16. They permit an
actual finite obstruction test in the separate return study.
[Raw masked results](../../benchmarks/batch-102-categorical-cubic-raw.json) ·
[Return carry witness](103-paid-return-screen.md) ·
[Independent review](../reviews/batches-101-102-independent.md)

```sh
mkdir -p .check/b102
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 \
  python3 -m experiments.stories_categorical_cubic fixture \
  ../prune-fhe/build/session-v2/assets/stories260K.bin > .check/b102/fixture.json
(cd experiments/quantized && GOMAXPROCS=2 go test -mod=readonly -p=1 -c -o ../../.check/b102/quantized.test)
(cd experiments/quantized && GOMAXPROCS=2 GOGC=100 GOMEMLIMIT=2000MiB \
  MOLLU_B102_FIXTURE=../../.check/b102/fixture.json \
  MOLLU_B102_RECEIPT=../../.check/b102/fresh.json \
  ../../.check/b102/quantized.test -test.v -test.run '^TestBatch102CategoricalCubic$')
python3 -m experiments.stories_categorical_cubic replay \
  | diff - benchmarks/batch-102-categorical-cubic-replay.json
```
