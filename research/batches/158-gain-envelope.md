# Batch 158 · Direct signed gain under a bounded phase error

Freeze on 2026-12-03 KST at `7d07bcc` after the exploratory
table sweep. Reconstruct B157's exact wide F40 gap from
the separately rounded F20 query and keys. Check the 33
public B154 projection fixtures against the reconstructed
dot and retain the B089 model, F13 projected values and
the `1/2000` absolute feature gate.

Use the single fixed nearest-F10 signed gain table

```
gain(i) = round_even(2^17 (sigmoid(i/2^10) − 1/2)),   |i| ≤ 19·2^10.
index(w) = round_even(w / 2^30).
out = Σ_h [(U_h + V_h)·2^16 + (U_h − V_h)·gain(index(w_h))] / 2^30.
```

Regenerate all table entries by correctly rounded high-precision
decimal exponentials and rational enclosures. Accept a word only
when both exact interval endpoints select the same nearest-even
integer. Test oddness and monotonicity. The numerical reference
remains the pinned binary64 model, since the test concerns the
declared finite output contract.

Run one full-grid envelope at each of `δ = 0, 2^-11, 2^-10`
in real gap units. A head may receive any additive error in
`[-δ,δ]`. Round the lower and upper perturbed F40 endpoints
exactly. Monotonic gain maps the interval extrema to those
endpoint indices, and the sign of the head difference selects
the lower and upper weighted contributions. Sum those choices
over eight independently perturbed heads. The extrema are
attainable for each feature separately under this model.
Keep counts, exact peak witnesses, and the centered integer
range in the realized output field `t=3,065,085,953`.
The disturbance model excludes a cryptographic tail bound.

Compute exact signed index width and the least power-of-two
table length under both ordinary embedding and the negacyclic
rule `A(i+M) = −A(i)`. Check every coordinate in the admitted
endpoint interval, including coordinates between observed
words. Retain a collision witness for the shorter fold.
Report logical cells and the conditional degree when allocating
16 exponent positions per cell, as in B089. The latter is
a geometry model for a particular stride.

A smaller real range with unchanged physical gap spacing
can only omit part of the table. Test exact clipping at
the Q17 saturation threshold and find the largest symmetric
clip of the unchanged table compatible with a 16,384-cell
negacyclic half. On the public B132 roster and the two full
gap-range witnesses, check that clip against the original
model. Also replay the exploratory F9 failing coordinate
at `δ=2^-11` with the rigorous table, to test the coarsening
that comes from halving the range at a fixed F10 index grid.

The logical F10 fold uses a half-torus interval of 32 real
gap units. B157's physical wide plaintext phase `w/T` uses
`T/2^41` real gap units per half-torus. Check the exact
antipodal pair admitted by the `2^-11` disturbance contract
using zero and B157's maximal positive word. A public phase
shift preserves antipodality. As a separate capacity check,
compute the first splitting field at or above `2^46+1`
and the consequent real gap scale drift. This identifies a
possible normalization input to a future bridge, and changes
the field and ciphertext-phase obligations.

A passing finite envelope qualifies the normal-form table
for protected bridge research. The measured wide BGV dot
is the input baseline. Actual extraction, phase conversion,
functional evaluation, return packing, full cost and related-key
security require separate evidence.

[B157 realized gap](157-two-limb-gap.md) ·
[B089 lookup geometry](089-two-token-logit-lookup.md) ·
[B036 signed fold](036-signed-activation-fold.md)

## Outcome

| Gap disturbance | Peak outward error | Features above gate | Centered numerator interval |
| --- | ---: | ---: | --- |
| 0 | 0.0003949732486291519 | 0 | [−1,532,486,916, 1,176,895,488] |
| `2^-11` | 0.00048220873728713204 | 0 | [−1,532,498,682, 1,176,895,488] |
| `2^-10` | 0.0007070347825323399 | 413 | [−1,532,555,995, 1,176,895,488] |

Each row covers all 16,777,216 features. At `2^-11`, the
exact peak is `17373400716489/36028797018963968` at pair
`(426,300)`, feature 20. The B153 output field `3,065,085,953`
contains all numerators in the first two rows. The third
row fails accuracy and overflows that centered range. It
would need a splitting prime of at least `3,065,511,937`
for width alone.

At `2^-11` the selected index interval is `[-18,536,18,772]`.
It needs 16 signed bits. The verified negacyclic table uses
32,768 folded cells and a 15-bit residue. Ordinary interval
embedding needs 65,536 cells. At 16,384 folded cells the
indices `−18,536` and `−2,152` alias, with gains `−65,536` and
`−51,256`. At the illustrative stride of 16 the valid folded
degree is 524,288.

The exact Q17 saturation starts at F10 index 12,777. Clipping
there preserves all words and leaves 32,768 folded cells.
The largest symmetric clip that fits 16,384 cells is ±8,202
indices. At `2^-11` it passed the frozen 35-pair sample, with
peak outward error near `0.000406739` over 2,240 features.
This smaller clip still needs a full-grid gate and a paid
encrypted clipping mechanism. Halving the input range at
fixed F10 spacing without compensating the grid gives the
F9 control. Its exact error at pair `(271,300)`, feature 20,
exceeds `0.0006956577` under `2^-11`.

The reconstructed B157 word nearest zero is `−1,237,938`
at head 0, pair `(149,501)`. It can reach zero with an
allowed disturbance. The maximum word is `20,155,919,186,173`
at head 2, pair `(282,421)`. Adding `101895/2` F40 units
reaches `T/2` at B157's realized `T=40,311,838,474,241`.
The two resulting torus phases are antipodal and require
gains 0 and 65,536. A single negacyclic accumulator on that
unnormalized phase fails the table contract. The unperturbed
maximum already rounds to exponent 32,768 in a unit-stride
degree-32,768 accumulator with the unshifted phase.

A separate arithmetic check on the reconstructed gap words
used `−19,901,900,506,562` at the minimum. Its antipode is
`508037461117/2`, which is `935589/2` F40 units from the
nominal word `254,018,262,764` at head 0, pair `(363,55)`.
The gains of that pair sum to `−57,986`, compared with
65,536 for the first pair. An affine output recoding of a
single negacyclic table has the same gain sum on every
antipodal pair. These two sums rule out that recoding for
this phase and disturbance contract.

At the dyadic span, the first splitting input field is
`70,368,744,210,433`. Reading its phase at 64 real gap units
per torus turn gives scale drift below `8.537e-9` on the
finite range. This is an arithmetic normalization candidate.
It needs a compatible ciphertext basis and fresh phase and
bridge checks.

The full scans ran on macOS ARM64 with CPython 3.12.0 and
NumPy 2.3.5. All 38,913 table words were determined by the
decimal enclosure. The verifier regenerates that table and
checks the exact archived witnesses, fold and field counts.
[Correctly rounded Decimal exponential](https://docs.python.org/3.12/library/decimal.html#decimal.Decimal.exp)

```sh
env OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 \
  uv run --no-project --offline --with 'numpy==2.3.5' \
  python -B -m experiments.stories_direct_gain_envelope \
  --checkpoint ../prune-fhe/build/session-v2/assets/stories260K.bin
python3 -B -m experiments.stories_direct_gain_envelope --verify
```

[Raw finite endpoint receipt](../../benchmarks/batch-158-direct-gain-envelope.json)
