# Batch 138 · Bin-local weights and a narrower centered field

The continuation at `671c359` prescribed a finite scope and
the 25-bit split before the full-grid experiment. The
24-bit split was fixed before the same scan. Keep the B102
cubic table, B132 gap words and unary precision, and the
B129 reference computation on the pinned checkpoint.
Use only the nominal bin, shared between the issuer's
selector and its prepared weights.

## Construction and exact contract

Let `β=word>>38`, let `G` be `word/2^31` rounded to nearest
even, and write `G=m+64θ` with `m=128β+64`.
The integer coordinate `G−m` is in `[-64,64]` when
the earlier fixed-point word falls in bin β, including
ties at either endpoint. For the signed B102 row
`a=(a₀,a₁,a₂,a₃)`, the native polynomial as a function of
`G` is `2^-17 ∑ⱼ aⱼ (G/512)^j`. Its local coefficient is

\[
b_k=\frac{64^k}{2^{44}}\sum_{j=k}^3
\binom{j}{k}a_j 512^{3-j}m^{j-k}.
\]

The binomial expansion gives `∑ₖ bₖ θ^k` exactly.
Move each power of `θ` into the issued right operand
`(U−V)θ^k/2^13`. Round the coefficient and right operand
separately to their public fractional bit counts. The counts
sum to a common output exponent F for each term. Add each
head mean exactly by multiplying `U+V` by `2^(F−14)`.
This changes the proposed integer plaintext representation.
The issuer still has the clear gap and unary operands and
computes its selector and weight inputs together.

| F | Coefficient bits | Right-operand bits |
| --- | --- | --- |
| 25 | (12, 15, 18, 20) | (13, 10, 7, 5) |
| 24 | (11, 15, 17, 19) | (13, 9, 7, 5) |

Use nearest-even ties for all fixed-point conversion. Check
all 512² ordered pairs × 64 output features at `1/2000`
against the declared binary64 model output. Accumulate
exact signed integer numerators with sufficient bounds.
Convert the dyadic result exactly to binary64 for the
comparison and enclose the rounded difference outward.
Recompute the near-threshold and saved witness subtraction
in exact rational arithmetic.

## Decision

F25 passes all 16,777,216 output words. The outward peak is
`0.000453748990269294`. The exact range
`[-47,889,377, 36,777,984]` requires an odd centered modulus
of at least `95,778,755`. The first prime that splits the
degree-16,384 plaintext polynomial is **95,813,633**, about
32 times smaller than the B136 field modulus. F24 misses
the error gate at 23 words, with worst error
`0.000600480282006` at `(282,426)`, feature 20. The retained
F25 maximum-error witness is `(432,300)`, feature 20.
Changing the bin while reusing original centered weights
changes the represented polynomial. This result therefore
uses exact deterministic issuer addresses and supersedes
neither the B129 error-window analysis nor the B136
encrypted failures.

The new prime raises the sufficient coefficient-error
margin at the original Q0 from about 2.939 M to 94.007 M
unscaled phase units. The new realized noise still needs
measurement. The public head mask has its own convolution
and can saturate that margin. The raw native key count
from B136 still loses the wire comparison. A composed
high-prefix schedule with baby step 512 and giant step
2,048 is the next viable bank to price. Its ideal recurrence
uses the existing table diagonal shift rule. Its extra
switch noise and latency require fresh native checkpoints.
No encrypted path or timing was run in B138.

The binomial identity and integer witness replay are exact.
The full grid supplies a finite enclosure against a
specified binary64 reference. No uniform model precision,
security equivalence or backend refinement is established.
Fixed-point encodings and piecewise polynomial selection
have prior art. The contribution here is the particular
narrower field profile for the measured cut and its checked
accuracy and width.
[Word-wise tables](https://globals.ieice.org/en_transactions/fundamentals/10.1587/transfun.2023EAP1114/_f) · [Existing B102 cubic](102-categorical-cubic-holdout.md) · [Exact grid receipt](../../benchmarks/batch-138-bin-local-grid.json)

## Reproduction

From the repository root with the pinned local checkpoint:

```sh
env OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 \
  python3 -m experiments.stories_bin_local_grid \
  --checkpoint ../prune-fhe/build/session-v2/assets/stories260K.bin --slab-size 8
python3 -m experiments.stories_bin_local_grid --verify benchmarks/batch-138-bin-local-grid.json
```

The second command replays the archived integer witnesses
and profile bounds without loading the checkpoint.
