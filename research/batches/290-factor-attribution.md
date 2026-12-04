# Batch 290 · Centered rescale accounts for the factor-local discrepancy

The exact transparent phase model reproduces B289’s left and
right factors within 4.36e-16 and 4.06e-16, respectively,
at the frozen 1e-8 attribution threshold. A replay that rounds
the scalar multipliers and divides exactly at each rescale
misses the same archive by at least 2.65818e-4 and 7.28487e-4.
The attribution therefore needs the centered rescale
residues in addition to coefficient encoding.
[Frozen threshold](290-factor-attribution-spec.md) ·
[Directed squared bounds and exact integer words](../../benchmarks/batch-290-factor-attribution.json) ·
[B289 paired native trace](289-factor-product.md)

| Factor | Coefficient-only error on fixed integer powers | Combined rounding error on those powers | Largest isolated rescale effect |
|---|---:|---:|---|
| Left | 1.12141e-4 | 2.72103e-4 | Q11 upper giant, 1.80704e-4 |
| Right | 7.18394e-5 | 6.57021e-4 | Q12 leading baby, 6.78883e-4 |

The table gives binary64 summaries of upper squared
bounds on the maximum complex norm before taking a square
root. The four rescale contributions can cancel at an
individual point, and their separate maxima need not share
a witness. The right leading drop leaves a scale of about
5,498.57 and its residue is multiplied by both stored T4 and
T8. The left upper giant leaves about 19,299.92 and its
residue is multiplied by T8. Those are branch-local scale
effects under the B289 schedule. B287's ceiling applies to
the different stock degree-28 schedule.
[Stock scale ceiling scope](287-upper-giant-spec.md) ·
[Integer rounding convention](https://github.com/tuneinsight/lattigo/blob/v6.2.0/schemes/ckks/scaling.go#L10-L43)

## Correspondence and rejection

Reuse B286's 64 signed input coefficients and its
negacyclic model with Y = X²⁵⁶, Y⁶⁴ = −1. The checker
replays the actual shift and reconstructs T2, T4 and T8.
It matches their archived complex coordinates and checks
the centered representative headroom at every modeled
drop. The two branch polynomials use the archived exact
dyadic coefficients and T8/T4 splits. A directed scale
interval resolves each integer scalar multiplier. The
coefficient-only numerator has two independently
constructed exact forms, a weighted sum of rounded scalar
terms and the same branch arithmetic with exact divisions.
Their equality and the exact sum of the four propagated
drop residues reconstruct the final transparent factor
phase coefficientwise. Directed complex evaluation then
checks the corresponding recorded slots. The native
archive supplies decoded readouts and zero-mask invariance,
with no native coefficient arrays for a byte comparison.
[Exact reconstruction](../../experiments/stories_b290_factor_attribution.py) ·
[Source input coefficients](../../benchmarks/batch-286-cosine-rounding.json)

At slot 8, the directed comparison of the original terminal
readout to 8/√(9+7e) certifies an error above 0.34507.
The original 5e-4 gate therefore remains decisively failed.
The result leaves error-bearing ciphertext phases and
fresh evaluation untested. It does not establish a lower
bound for another arrangement of the same factors or an
alternative scale schedule. No new encryptions, key
objects or timing measurements were issued. Operation
counts and represented bytes remain those of B289.

## Reproduction

This local Python 3.12.12 standard-library replay consumes
the pinned B289 candidate and native receipt, B284 profile
and B286 phase archive. It ran on macOS arm64. No Go
rerun or new cryptographic observation was needed.

```sh
python3.12 -B -m experiments.stories_b290_factor_attribution --verify
```
