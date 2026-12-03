# Batch 195 · Halve the coarse grid with blockwise dither

Public blockwise subtractive dither reduces B192's
quadratic coarse grid from 65,536 to 32,768 cells under
a packet failure bound of $2^{-40}$ over the dither.
The existing seed-sized key model still exceeds B168
when the required return is charged. The grid
reduction is an exact probabilistic and clear
numerical result. No new encrypted timing was run.
[Frozen protocol](195-block-dither-spec.md) ·
[Exact receipt](../../benchmarks/batch-195-block-dither.json)

## Uniform residual without a secret-dependent body

For each one-of-three block include the unselected
alternative as word zero. Draw one public $u_j$
uniform among the half-integer midpoints of the unit
intervals in $[-Δ/2,Δ/2]$, independently per block
after the input is fixed. Apply the same $u_j$ to all
four alternatives. Quantize each available word onto
the $Δ$ lattice, and subtract the sum of the public
dithers from the body before its own rounding. The
zero word still rounds to zero. The usual block key
can therefore select only among the nonzero
candidates. For any fixed legal source secret, let
$a_j$ be its selected word. The unrounded sum is
unchanged by the dithers and the public subtraction.

Since $a_j$ is integral, the map
$u_j↦Δ·RN((a_j+u_j)/Δ)−a_j−u_j$ permutes the
centered midpoint set. It has no ties when Δ is even.
The rounded errors for the selected words are
independent and centered even for a fixed adversarial
mask. The body error can correlate with all of them,
and its absolute value is at most half a cell. The
exact residual from the body and selected terms
remains an affine function of the source secret, as
required by B192's correction. The replay checks the
uniform law exhaustively for six small grids and
the affine identity on 32 seeded 229-block tuples.
[Dither literature](https://ieeexplore.ieee.org/document/256489/) ·
[Derivative compensation](https://eprint.iacr.org/2026/1533)

The midpoint exponential moment is bounded by the
uniform interval integral by convexity. After dividing
by Δ, its bound is $\sinh(t/2)/(t/2)≤\exp(t²/24)$.
The coefficient inequality follows from
$(2n+1)!≥6^n n!$, since $(2n+1)(2n)≥6n$.
With 229 blocks, the two-sided bound at 37 cells is
$2\exp(-6·37²/229)$. The union bound over all 264
tracked lanes including warmup is below $2^{-40}$.
The rational verification uses $2·264·2^{40}<2^{50}$
and $6·37²/229>50\log 2$, with $\log 2<7/10$
certified by the positive exponential series. There
is no assumption of independent lane events.

## Repriced Taylor correction

The bound is 37.5 cells including the public body.
Feed the resulting physical error $37.5·64/S$ into
B192's quadratic or linear Taylor remainder. Keep the
exact continuous phase envelope and the same
F13 output reference. Both qualifying supports have
zero occupied antipodal conflicts.

| Taylor order | Smallest qualifying screened grid | Gain error upper bound | Weighted feature error upper bound |
| --- | ---: | ---: | ---: |
| Quadratic | 32,768 | `5.767122e-5` | `3.567011e-4` |
| Linear | 131,072 | `6.624957e-5` | `3.654428e-4` |

The quadratic claim leaves 5,578,752 modeled interior
external products in the pinned extended loop across
256 lanes, half of the B192 count. Issued residual
selectors, field layout and the precision of the
coarse value return are separate. The late-residue
partial cost remains 67,307,288 B with one modeled
wide switch, above B168's complete 64,493,158 B.
The probability bound concerns only dither after
conditioning on the B192 phase error. Repetition
across packets needs its own failure composition.
These results supply no measured CPU advantage,
concrete security assessment or end-to-end
encrypted precision certificate.

~~~sh
python3 -B -m experiments.block_dither_screen |
  diff - benchmarks/batch-195-block-dither.json
~~~
