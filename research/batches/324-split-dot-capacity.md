# Batch 324 · Two exact dot branches need two split-field panels

The exact two-precision dot contraction requires at least
32,768 independent right-factor sketch coordinates for 32 queries,
64 features and eight heads. A separated bilinear schedule can put
at most one such coordinate in each product slot over a fully
split field. It therefore needs at least four degree-8,192 or
eight degree-4,096 product vectors in the frozen model.
[Frozen statement](324-split-dot-capacity-spec.md) ·
[Lean witness](../../experiments/ReferenceSplitDotCapacity.lean)

Fix a right word in one query, head, feature and precision branch.
Probe the left operand with a unit vector selecting that head.
The corresponding raw dot output is exactly the right word.
Distinct words can be recovered using the same right sketch and
different probes. Equal sketches must agree on every right word
and the linear sketch is injective. Its source dimension is
`2 × 32 × 64 × 8`. The direct scheme sending all right words
attains this dimension. This is the usual flattening argument
for bilinear complexity, expressed through a linear sketch so the
decoder can even use an arbitrary function of the sketch and
the left input. [Tensor flattening, §2](https://people.tamu.edu/~jml/simonsclass.pdf#page=32)

The field-span argument for the two input precisions uses
nearest-even quantization. If the coarse and fine bit counts are
`c<f`, the raw values `2^-f` and `2^-c` give respectively
`(0,1)` and `(1,2^(f-c))`. These vectors span the pair even
in characteristics dividing the power of two. With independent
raw inputs, and zero permitted, selecting one such input at a
time spans all right coordinates. Probing shared gain indices is
sufficient. A linear bilinear implementation exact on that
product domain consequently extends to its vector span.

Keep this scope when pricing a joint layout. A second computation
that only exposes an accumulated energy need not recover the
second raw dot under this interface. Shared difference precision
removes the extra right coordinates. Nonlinear digit extraction,
different plaintext rings and layouts specialized to correlated
inputs have separate obligations. The slot lower bound is neither
a modulus or security estimate nor a latency measurement.

```sh
source tools/lean-env.sh
lake env lean experiments/ReferenceSplitDotCapacity.lean
```
