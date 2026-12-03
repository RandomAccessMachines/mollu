# Batch 152 · Fixed F30 one-product prescreen

Freeze at `1ea6ef84411ea3a64bb9dd66d4cd7a3259ad454f`
with B151's single F29 failure archived. Replay at F30
passes all five distinct archived B144, B147 and B151
peak and extremum coordinates. The sole F29 counterexample
passes that replay at `0.0003783065839277344`. These checks
justify one full-grid prescreen. They do not determine its
maximum error.

Fix the B151 signed half-bin chart, F13 unary inputs,
exact nearest-even gap convention and B144 model reference.
Use `A₀ = round_even(2^17 C₀)` and
`A₁ = round_even(2^12 C₁)` for the exact affine coefficients
of the selected row in `θ = H/32`. The per-head numerator is

```
(U + V) * 2^16 + (U − V) * (A₀ + A₁ * H).
```

The denominator for the sum over eight heads is `2^30`.
Keep the `1/2000` absolute feature-error gate over all
512² ordered pairs and 64 features. There is no coefficient
fitting, domain modification or further retuning. Count
errors against the binary64 reference with the outward
enclosure and exact tie and gate checks used in B151. Preserve
the exact maximum and signed range witnesses. Use exactly
one full scan and report the least splitting prime capable
of representing the observed centered interval.

The recorded F29 extrema and `|D|≤10,611` enclose the
F30 numerator by `|z|≤1,535,248,788`. The witness lower
bound and the resulting capacity upper bound put the first
splitting prime between `3,065,085,953` and `3,070,722,049`.
Check the new field, the unsigned wire word size, the integer
ingress magnitudes and the centered phase threshold against
the B150 ring basis. The candidate keeps B150's Q/P and
sampler only in a separately executed native follow-up.
The new `t` changes its arithmetic and phase behavior.

A pass supports testing B151's single-product character
construction at the newly identified field. A failure closes
this second fixed lattice. It directs later work toward a
different approximation or representation mechanism. Both
outcomes concern a finite plaintext model. The native phase,
sampling reliability, execution cost and security remain
separate gates.

[B151 exact result and witness replay](151-round-free-character-grid.md) ·
[B150 whole encrypted cut](150-character-affine.md)

## Outcome

All 16,777,216 outputs pass. The exact peak at pair
`(421,334)`, feature 20, is `4075954872335/9007199254740992`,
with numerator `−537,781,168` and outward enclosure
`0.0004525218946599408`. The full scan recovered the same
centered extrema as the prior witness-only replay,
`[-1,532,451,435,1,176,895,488]`. The least centered modulus
is `3,064,902,871`. The first splitting prime at degree
16,384 is `3,065,085,953`, which fits unsigned 32-bit words.

On the admitted grid, the active coefficient maxima are
`|A₀|≤65,536` and `|A₁|≤64`. The exact affine factor lies
in `[-65,536,65,536]` and `|D|≤10,611`. The integer arithmetic
stays strictly below `2^53`. An independent scalar derivation
checks the outputs at the archived extrema and peak.

The proposed B150 basis is coprime to the new field. The
pinned Lattigo construction gives generator 3, root
`1,719,873,750`, and row-zero head ratio `231,556,388`,
whose square is `−1` in the field. The proposed high and
value scales are `2,032,712,391` and `2,032,319,175`.
With the existing `q₀`, centered phase remains inside
half the modulus for a coefficient residual up to
`376,146,548` and an encoded plaintext coefficient at most
`t−1`. This is an arithmetic guard. A native diagnostic
must check the actual error under the stock ternary and
Gaussian samplers and the complete Q/P transcript.

The scan ran once on macOS ARM64 with CPython 3.12.0
and NumPy 2.3.5. The lightweight verifier rebuilds the
table from different polynomial identities, checks the
witnesses and outward conversion, and independently
recomputes the least splitting prime. A follow-up can
now test the one-product character circuit at that field.

```sh
env OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 \
  uv run --no-project --offline --with 'numpy==2.3.5' \
  python -B -m experiments.stories_round_free_f30_grid \
  --checkpoint ../prune-fhe/build/session-v2/assets/stories260K.bin
python3 -B -m experiments.stories_round_free_f30_grid --verify
```

[Exact grid receipt](../../benchmarks/batch-152-round-free-f30-grid.json)
