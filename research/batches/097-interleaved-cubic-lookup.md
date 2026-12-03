# Batch 097 direct cubic output at shared coarse addresses

Frozen on 2026-12-03 KST at `1dfb36a` after Batch 094's failure
and before evaluating any Batch 097 profile. The shared
accumulator's large public differences amplify noise. Instead
store the four coefficients of each local cubic directly, with
one common realized address. Compare one aligned interleaved
rotation to four separate rotations in a ring one quarter the size.
The latter uses one smaller bank shared across rotations.
[Observed amplification](094-masked-multivalue-lookup.md) · [Aligned multiple-output rotation, §3.1](https://eprint.iacr.org/2024/323.pdf#page=12)

Use gap bins of width `h=1/4`, signed origin −77, and eight coarse
addresses per bin. A bin selected within one bin width of the true
gap covers `|g-c|≤3/8` at its center. Use cubic interpolation of
`sigmoid(g)−1/2` at `c±3/8,c±1/8`. Clip complete bins at ±12 to
the centered constant tails. Expand in global powers of the
original retained `g`. At scale `2^17` round in descending
degree order, compensating coefficients at the public bin center
to bound rounding error in the local interval. This compensation
requires no encrypted center in the successor. Each coefficient
has its own dyadic torus scale chosen from the public folded
integer table to reserve a centered quarter-turn guard.

Before encryption validate the signed table, discrete rounding
and the analytical approximation bound. For the ordinary active
bins the interpolation factor on `[-3/8,3/8]` is at most
`(3/8)^4 · 16/81`. The fourth derivative of centered sigmoid
has magnitude at most `1/2`, giving a remainder at most
`(3/8)^4 · (16/81) / 48`. For the clipped tails allow that the
decoder selected a neighboring bin. Add the dyadic upstream
gap approximation bound from Batch 089 and charge the maximum
post-projection head sensitivity. This is a deterministic
finite-model envelope conditional on its address window.

Pair the two layouts on the full masked short input, same
820-dimensional block-binary secret and same
diagnostic input roster as Batch 094. Use two fresh secret draws.
Use the pinned error samplers and rank one in each ring. Test
15-bit digits at depth two and 12-bit digits at depth three.
Across arms GLWE secrets share their realized short prefix and
have independently sampled tails at each degree. Within a layout
reuse its secret across the two decompositions with fresh bank
errors. These are research parameters with unverified security.

Encode the unnoised input as `g/64 − 2^−12` in torus units.
Publicly round every component to a multiple of `2^53` in word
units, switching to the coarse modulus `2048`. For the small
ring use four ordinary rotations at degree 1,024. At degree 4,096
this same ciphertext's backend switches each component to an
exponent divisible by four. Put four outputs at offsets 0–3
per coarse address. The packed rotation shares the exact same
coarse selected index before extracting at those four offsets.
Recover the intended signed words independently, including all
folded tails, and test native sample phase against the
corresponding phase coefficient.

Report the sampled address envelope, max decoded cubic error
against the fixed all-pair sensitivity and remaining feature
budget, final error on all four model pairs, complete local
online CPU and allocation counts, serialized and raw bank bytes
and the LWE dimension per output. Charge four returned samples
per head. Observe phase wrap before interpreting real arithmetic.
The comparative CPU sample is diagnostic. The four-rotation
control has the same arithmetic word proxy before sample extraction
and a quarter the bank footprint at fixed gadget depth.

The scope is an isolated torus nonlinear operator. The full
round trip must still retain the original encrypted gap powers,
finish the cubic and value product at the required layer boundary,
return into the ordinary CKKS phase with compatible scale and
error, and charge both bridge banks. Model the common ordinary
handoff and bounds before claiming deployment benefit.
[Carry and scale gate](096-torus-carry-return.md) · [Packed CKKS control](095-factored-gap-control.md)

## Outcome

The canonical integer table has four protected torus shifts
`46,46,48,50`. The original conditional clear feature bound is
`2.83715e-4`. The four-pair envelope independently computed
with exact archived weights is `1.83168e-5` before encryption.
The local experiment completed 432 evaluations across two
independent short-secret draws. All eight arms passed the four
sampled model pairs at `5e-4`. Native sample extraction agreed
with the corresponding GLWE phase in all four lanes.
[Public table and accuracy bound](../../benchmarks/batch-097-interleaved-cubic-fixture.json) ·
[Full raw data](../../benchmarks/batch-097-interleaved-cubic-raw.json)

| Digits | Layout | Raw key | Peak sampled feature error | Median local CPU by draw |
| --- | --- | ---: | ---: | ---: |
| 2 | 4 × 1,024 | 51.25 MiB | 1.811e−5 | 32.547, 32.680 ms |
| 2 | 1 × 4,096 | 205 MiB | 4.493e−4 | 36.287, 36.289 ms |
| 3 | 4 × 1,024 | 76.875 MiB | 1.271e−5 | 45.262, 45.368 ms |
| 3 | 1 × 4,096 | 307.5 MiB | 1.951e−5 | 50.438, 50.406 ms |

Each arm serializes 40 bytes beyond its raw key count. The
matched median CPU ratios of the smaller ring to the
interleaved ring are 0.8963 and 0.9009 for two digits and 0.8972 and
0.9000 for three digits. These are unrepeated diagnostic windows.
The smaller scheme emits four masks of 1,024 words rather than
four of 4,096. Source correlation, confidentiality across the
declared key distributions and downstream memory are separate.

The miss at `model:478:375:2` in the second draw occurs in both
layouts and at both decompositions. It selects bin −3 where
the original envelope allows bins −2 through 0. It does not
cause a sampled feature failure. The original address gate
fails. The three-digit small-ring path alone clears the earlier
coefficient and realized residual margins in both draws.
[Signed replay](../../benchmarks/batch-097-interleaved-cubic-replay.json) ·
[Independent review](../reviews/batch-097-independent.md)

The smaller layout wins the within-torus comparison and moves
the return dimension into the range documented by the pinned
real conversion example. Its eight-head low-level work proxy
is 322,437,120 words with three digits, about 30.2% above the new
direct odd CKKS proxy. Word traffic cannot compare CPU time
across these two backends. Reaching the ordinary level-11
successor from a level-14 return requires precomputed gap
powers. In the cited one-P cap model, raising all three gap
fold maxima to Q16 and the relinearization cap to Q17 drops the
gross difference from 365 to 231 MiB. The three-digit small
bank leaves 154.125 MiB for the two bridges and any additional
material. The budget assumes the same rotation identities can
close their existing uses.
[Revised address bound](098-cubic-address-envelope.md) ·
[Direct CKKS counterfactual](095-factored-gap-control.md)

## Reproduction

```sh
mkdir -p .check/b097
python3 -m experiments.stories_interleaved_cubic \
  --b094 benchmarks/batch-094-masked-multivalue-fixture.json \
  --verify benchmarks/batch-097-interleaved-cubic-fixture.json
(cd experiments/quantized && GOMAXPROCS=2 go test -mod=readonly -p=1 -c -o ../../.check/b097/quantized.test)
(cd experiments/quantized && GOMAXPROCS=2 GOGC=100 GOMEMLIMIT=2500MiB \
  MOLLU_B097_FIXTURE=../../benchmarks/batch-097-interleaved-cubic-fixture.json \
  MOLLU_B097_RECEIPT=../../.check/b097/fresh-raw.json \
  ../../.check/b097/quantized.test -test.v -test.run '^TestBatch097InterleavedCubic$')
python3 -m experiments.replay_stories_cubic \
  | diff - benchmarks/batch-097-interleaved-cubic-replay.json
```
