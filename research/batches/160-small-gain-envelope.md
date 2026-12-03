# Batch 160 · Small direct-gain LUT geometry

Freeze on 2026-12-03 KST at `7d07bcc` after the B158
hold-out grid and before the clipped full-grid run. Keep
the B157 exact F40 input words, B158 binary64 reference,
F13 value operands, F30 output, `1/2000` feature gate,
and centered output field `t=3,065,085,953`. The archived
B158 full F10 grid passes all 16,777,216 features at zero
error and at `2^-11`. At `2^-11` its peak is
`0.00048220873728713204`, its numerator interval is
`[-1,532,498,682,1,176,895,488]`, and its compatible
negacyclic table takes 32,768 cells. Reproduce that result
at the same geometry as a check on the new scanner.

Run the separately frozen clipped F10 control at the
largest admissible unchanged table clip `±8202`. Round
endpoints nearest-even, clamp the result to that interval
and use the B158 Q17 table. Check the full grid under zero
disturbance, B159's ingress subbudget `2^-13`, and B158's
total allowance `2^-11`. This is a conditional encrypted
clip contract. Applying it before a programmable bootstrap
requires a separate protected operation. The test distinguishes
possible smaller LUT geometry from free input clipping.

Scale proportional torus inputs so phase `g/R` represents
real gap `g` at period `R`. Test logical periods `R=64,32`
and negacyclic degrees `N=16384,32768,65536`, with one
exponent position per index. The exact integer index is
nearest-even to `2N g/R`. Its Q17 word is nearest-even
to the usual centered sigmoid evaluated at that grid point.
Use the same high-precision enclosure as B158 at every
resolution, with no fitting, scale retuning or hidden clip.

For each disturbance, enumerate the actual union of rounded
indices reachable by any B157 input under that disturbance.
The encoder must give the same signed word to every pair
of those indices that alias modulo `N`, with sign reversed
for each odd quotient difference. Record a reachable pair
and its exact supporting gap perturbations for each rejected
case. A period that wraps an admitted input does not get a
waiver of the signed-table check. Evaluate full-grid numerical
and centered output gates only for compatible tables. Count
rejections separately and preserve the B158 hold-out control.

The performance comparison and actual phase ingress belong
to separate experiments. A compatible table and a passing
endpoint envelope establish clear finite arithmetic. They
leave encryption noise, LUT noise, return conversion, clipping
and runtime open.

[B158 finite hold-out](158-gain-envelope.md) ·
[B159 ingress contract](159-coefficient-gap-phase.md) ·
[B157 exact gap inputs](157-two-limb-gap.md)

## Outcome

The unchanged F10 table clipped at ±8,202 is phase-compatible
at degree 16,384 and fails the feature gate at every tested
disturbance. It fails 9 features at zero error, 11 at `2^-13`
and 18 at `2^-11`. The respective peak errors are
`0.0005927448078293375`, `0.0006088611280515578` and
`0.0006088611280515578`. All three centered numerator ranges
fit the B153 field. The earlier 35-pair probe therefore
does not qualify this full grid.

Every direct period-32 grid fails the signed alias check,
including at zero disturbance. At degree 16,384, actual
nominal indices `−18,535` and `−2,151` alias, with gains
`−65,536` and `−51,244`. The same obstruction occurs on
the finer proportional grids. Those arms carry actual
reachable witnesses and no numerical outcome.

| Period 64 degree | Fraction bits | Peak at 0 | Peak at `2^-13` | Peak at `2^-11` | Failures at `2^-11` |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 16,384 | 9 | 0.000446391542 | 0.000455655906 | 0.000695657746 | 19 |
| 32,768 | 10 | 0.000394973249 | 0.000394973249 | 0.000482208737 | 0 |
| 65,536 | 11 | 0.000387981810 | 0.000397388168 | 0.000468325184 | 0 |

All period-64 arms are phase-compatible and fit the B153
field. The degree-16,384 grid passes at zero and `2^-13`.
It requires all additional pre-table displacement to stay
within that total allowance. The degree-32,768 F10 control
reproduces B158 at zero and `2^-11`, including its exact
range and error. It has the smallest passing degree among
these grids at the original `2^-11` allowance.

### Exact rejection of the symmetric clip family

The supplemental replay exhausts integer cap radii 0 through
8,202 on the two archived features `(404,421,20)` and
`(270,417,20)` at zero disturbance. Every cap fails at least
one. The minimum worst error on these two witnesses is
`1334742647833/2251799813685248`, first reached at cap 8,180.

Every radius of at least 8,203 includes two unchanged, reachable
indices, `−8,203` and `8,181`. Their exact B157 words are
`−8,807,845,761,775` at head 2 and pair `(293,133)` and
`8,784,581,456,094` at head 0 and pair `(350,421)`. The gains
are `−65,493` and `65,492`. Their index difference is 16,384,
so the same physical coefficient would need contradictory
signed values. The replay reconstructs both original projection
dots from their archived F20 operands. This closes all integer
symmetric clips for the unchanged F10 table at period 32 and
degree 16,384. Other table fits and representations remain open.

The full campaign ran once on macOS ARM64 with CPython 3.12.0
and NumPy 2.3.5. The witness-only supplement was appended
afterward and preserves the original full-scan source hash.
The verifier checks both. To reproduce a fresh full receipt
from the pinned public checkpoint with all proofs attached:

```sh
env OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 \
  uv run --no-project --offline --with 'numpy==2.3.5' \
  python -B -m experiments.stories_small_gain_envelope \
  --checkpoint ../prune-fhe/build/session-v2/assets/stories260K.bin
python3 -B -m experiments.stories_small_gain_envelope --verify
```

[Raw finite, alias and clip-family receipt](../../benchmarks/batch-160-small-gain-envelope.json)
