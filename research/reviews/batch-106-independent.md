# Batch 106 independent review

Reviewed on 2026-12-03 KST at `1b6d2f2`, with the new executable
and receipt bound by SHA-256. The reviewer authored the Batch 104
parameter screen. The encrypted implementation and campaign were
separately authored and executed. The review checked the frozen
protocol, pinned backend, executable arithmetic, and archived
numerical evidence, and ran the small exact cut regression on
the recorded binary.
[Protocol](../batches/106-raised-cubic-parameters.md) · [Raw receipt](../../benchmarks/batch-106-raised-cubic-raw.json) · [Archived replay](../../benchmarks/batch-106-raised-cubic-replay.json)

## Arithmetic and gates

The test sets `N=2048`, GLWE rank 1, short dimension 630 and
blocks of length 2. Normalized short and GLWE encryption widths
are `2^-15` and `2^-50` respectively. The two banks use
base `2^15` with two digits and base `2^11` with three. Both modes
use the same original short ciphertext and shared underlying
short/GLWE secret within each draw. Each mode receives a separately
sampled bank under that secret. The replay sees distinct banks
and 94 fresh packet hashes in each of two draws. Each mode
goes first 47 times per draw. The archived raw file hashes to
`5348ce0070b3c6b6a51b33fdb3c325afd34261692e2cee809708d154565d3eef`.
[Test source](../../experiments/quantized/stories_raised_cubic_test.go) · [Parameter and exposure screen](../batches/104-cubic-security-screen.md)

For fractional mask words `f₀,f₁` at step `D=2^53`, put
`eᵢ=D·bᵢ−fᵢ` for rounding choices `bᵢ∈{0,1}`. The
error in one key block is uniform over `0,e₀,e₁`. Its
variance multiplied by 9 is `3(e₀²+e₁²)−(e₀+e₁)²`.
The Go threshold increments compare this objective at the
allowed sorted cuts, with compensation `−Σ(e₀+e₁)/3`
before body rounding. The 16-by-16 exact enumeration passed.
The live code checks each rounded mask and body maps to an
even backend exponent. Even negacyclic shifts preserve the
even and odd coefficient streams in each LUT. Two such LUTs
give four extractions and the expected negacyclic sign is
recovered from the realized signed address. The pinned
sample extraction reverses each component around the selected
index, negating the wrap, so the extracted LWE phase equals
that GLWE coefficient under the flattened secret. Both arms
record the same realized addresses on all pairs.
[Pinned coefficient extraction](https://github.com/sp301415/tfhe-go/blob/1aaad14d98de/tfhe/glwe.go#L211-L223)

I independently indexed the signed table with `floor(address/8)`,
recomputed the four integer lane errors and evaluated the
cubic through an explicit power sum over exact fractions. The
projection used all 64 recorded weight coordinates against
the held-out public reference. The original lane limits in
torus words are `7657116497920`, `5793910702080`,
`5668560051200`, and `7178368286720`.
[Fixed caps](../../benchmarks/batch-099-cubic-joint-noise.json) · [Holdout fixture](../../benchmarks/batch-102-categorical-cubic-fixture.json)

| Draw | Mode | Maximum address displacement | Per-lane cap misses | Largest feature error | All gates |
| --- | --- | ---: | --- | ---: | --- |
| 0 | Two digits | 7 | 10, 21, 20, 16 | 5.03206e−5 | Fail |
| 1 | Two digits | 8 | 8, 19, 15, 7 | 1.71636e−4 | Fail |
| 0 | Three digits | 7 | 0, 0, 0, 0 | 1.04399e−5 | Pass |
| 1 | Three digits | 8 | 0, 0, 0, 0 | 1.40526e−5 | Pass |

Both modes met the ten-step address and `5e-4` sampled feature
gates. The two-digit mode fails the separate lane contract on
both draws. The three-digit mode passes all three sampled
gates with the exact same public caps. These are stand-alone
lookup measurements. The trusted projection and phase checks
occur after evaluation and the receipt contains no encrypted
CKKS return. The encrypted Go diagnostic writing the artifact
can exit successfully with a failed numerical mode. The replay
and the table above carry the disqualification.

## Cost and security

Each serialized bank measured 82,575,400 or 123,863,080 bytes
as predicted, including the 40-byte header. The paired quotient
of three-digit to two-digit local wall times has median 1.3831
and 1.3692 by draw. These diagnostic timings charge rounding,
both rotations and extractions with both alternatives resident
and shared environment activity uncontrolled. The two-digit
mode is numerically ineligible. Modeled eight-head costs are
165,150,720 and 247,726,080 words, as in Batch 104. The latter
slightly exceeds the ordinary packed CKKS complete modeled
gadget segment (247,595,008 words) before conversion or further
cubic arithmetic. This is a kernel-agnostic size/work proxy.
[Geometry and noise model](../../benchmarks/batch-104-cubic-security-screen.json) · [Packed CKKS gate](../batches/105-packed-odd-gap-gate.md)

The new GLWE noise width is 0.3 bits above the independent
uniform-binary reference. The short key is categorical and
shared with the GLWE target. Batch 104's IID model returns
124.486 bits on a proxy for the short LWE setting and 131.354
for a separate known-message GLWE proxy. Neither estimates
the actual categorical and related-key transcript. The nominal
Gaussian scales, larger degree and smaller lane errors establish
no security category. The two alternatives' bank bytes are
individually counted. Jointly deploying them would add a second
bank under the same secrets. The reported source key weight
counts nonzero entries of the long extraction key, as used
by the trusted carry diagnostic on ephemeral draws.
[Batch 104 conditions](../batches/104-cubic-security-screen.md) · [Block-binary prior art](https://eprint.iacr.org/2023/958.pdf#page=9)

## Recheck of the proposed scalar return

For each passing three-digit sample let `x = 2^64·carry + phase`
and `y = phase`, from the receipt's signed lift. Use the same
phase error budget `4301740299064802441/72936040891964284993536000`
of a torus unit as Batch 103. Sort by `x` after retaining
`|y|` strictly above the budget in torus words. Count sign
runs of `y`. Consecutive runs with strictly increasing `x`
require a root of the decoder's real component if it meets
that budget. The resulting restricted witness requires
degree at least 62 or 69 for one decoder shared by all lanes
within a draw. Even separate lane-three decoders would need
degree at least 37 or 33 in the respective draws. The
level-19 to level-14 scalar path allows degree at most 32
under the existing depth model. Applying this return model to
the passing raised profile therefore fails on both draws.
An input-dependent, carry-aware, vector-valued or cross-ring
return has different obligations.
[Return contract and depth model](../batches/103-paid-return-screen.md) · [Budget receipt](../../benchmarks/batch-103-paid-return-screen.json)

| Draw | Runs across all lanes | Per-lane runs |
| --- | ---: | --- |
| 0 | 63 | 36, 1, 31, 38 |
| 1 | 70 | 32, 1, 30, 34 |

## Batch 105 boundary and disposition

The Batch 105 tuned stock evaluator remains the strongest
executable operator comparator at its stated cut. It freshly
encrypts the input at the new tuned scale, so that does not
verify that a preceding encrypted dot produces the same scale.
The Go scan checks layout and every decoded slot for finite
values. The archive contains the maximizing replica witness
and aggregate maxima, so replay checks the recorded witness
without independently re-scanning all original decrypted
slots. A first-pair warmup discards its error, while the timed
evaluation explicitly records errors and its gate. That does
not invalidate the archived timed outcomes. Future confirmation
should verify warmup as well and retain complete replay evidence
if an independently checked global maximum is required.
[Packed gate source](../../experiments/quantized/stories_odd_gap_gate_test.go) · [Boundary defined before execution](../batches/105-packed-odd-gap-gate.md)

Accept the paired lookup arithmetic and sampled three-digit
qualification. Reject the tested two-digit candidate under the
frozen lane caps and close the proposed scalar return under the
level and error contract. The measurements give no complete
hybrid performance or security ranking. The next discriminating
comparison is a real encrypted CKKS ingress producing the
tuned gap scale and continuation through the value-product
boundary, unless a genuinely distinct paid return is specified.

```sh
.check/b106/quantized.test -test.v -test.run '^TestBatch106ExactPairCut$'
python3 -B -m experiments.stories_raised_cubic \
  --raw benchmarks/batch-106-raised-cubic-raw.json \
  --binary .check/b106/quantized.test \
  | diff - benchmarks/batch-106-raised-cubic-replay.json

python3 -B - <<'PY'
from fractions import Fraction
import json
from pathlib import Path

def load(name):
    return json.loads((Path('benchmarks') / name).read_bytes())

q = 1 << 64
budget = load('batch-103-paid-return-screen.json')['actual_masked_carry_observations']
margin = Fraction(budget['normalized_phase_error_budget']) * q

def sign_runs(points):
    chosen = []
    for x, y in sorted(points):
        if abs(y) > margin and (not chosen or (chosen[-1][1] < 0) != (y < 0)):
            chosen.append((x, y))
    assert all(a[0] < b[0] for a, b in zip(chosen, chosen[1:]))
    return len(chosen)

for draw in load('batch-106-raised-cubic-raw.json')['draws']:
    lanes = [[] for _ in range(4)]
    for probe in draw['probes']:
        result = probe['modes'][1]
        for k, (phase, carry) in enumerate(zip(result['sample_phases'], result['lift_carries'], strict=True)):
            lanes[k].append((carry * q + phase, phase))
    print(draw['draw'], sign_runs(sum(lanes, [])), [sign_runs(lane) for lane in lanes])
PY
```
