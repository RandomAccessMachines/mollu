# Batch 052 independent model and arithmetic review

I independently reproduced the selection from the three
development cohorts. Direct cosine sums at the first-kind nodes
recover the recorded coefficient arrays to within `2e-14`.
Monomial Horner evaluation recovers the mesh and the full-block
errors. Degree 10 is the lowest tested degree that passes every
frozen check. Its mesh error is 0.00293773. Degree 8 passes the
observed development output gates and exceeds the scalar mesh
threshold at 0.00944534. The choice is specific to the preset
mesh policy and tested interpolants.
[Frozen conditions](../batches/052-interval-controlled-ffn.md) ·
[Transfer receipt](../../benchmarks/batch-052-stories-ffn-transfer.json)

The largest preset step passing all development drift tests is
`1/64`. At `1/32`, each development cohort exceeds the 2%
row drift gate, with 4.00% to 4.46% observed. The fresh 256
rows agree with the recorded separated and stepped results.
The stepped profile has aggregate error 0.2887% and worst-row
error 2.3698%. Removing the eight rows whose feature bytes
recur in development leaves 248 rows and retains both passes.
Rows within one context share a prefix, so the independent
sampling unit is the context.

## Exact difference and coefficient reconstruction

I checked the capture and profile hashes and expanded each
exported binary64 Chebyshev polynomial into exact rational
monomials. The input and matrix words are exact binary32
values. Dividing the gate coordinate by five produces a
rational input. For each monomial `a[n] t^n` in the primitive
I accumulate terms with odd `j`, using coefficient
`a[n] choose(n,j) (-1)^(j/2) ε^(j-1)` on
`t^(n-j) U^j`. The `j=1` terms include the effect of
rounding the primitive separately from the exported gate.
Subtracting the separated polynomial and multiplying by the
actual down matrix reproduces the full 256-row difference.
This check uses the signed binomial expansion. The archived
path evaluates the Gaussian polynomial by Horner's rule.

The maximum has the exact signed fraction recorded at zero-based
held-out row 13 and output coordinate 19. It is positive with
absolute magnitude 0.0055421264498118775. Exact integer cross
products also verify `|t| ≤ 1` and `|U| ≤ 8` on those rows.
The box bound covers the stipulated domain and is much larger
than the sample maximum. The finite mesh and exact differences
give separate evidence from a uniform approximation or
encrypted precision certificate.
[Lean odd-power identity](../../Mollu/ComplexStep.lean) ·
[Gaussian Horner replay](../../experiments/stories_ffn_integrated.py)

Multiplying the five exported binary64 monic real quadratics
and the leading scalar as rationals gives the same recorded
coefficient L1 defect, about `1.651e-13`. This bounds their
plaintext reconstruction error on `|t| ≤ 1`. The common
quadratic preparation keeps the relinearized square at
scale `Δ²`, multiplies the gate by the rounded integer
`round(bΔ)`, interprets that term at `Δ²`, and adds the
constant at the same scale before resizing the modulus.
Each leaf then has scale `Δ²/q[level]`. The product tree
accounts for the actual prime removed at the minimum operand
level. Absorbing the leading scalar in the down weights restores
the same target polynomial, subject to coefficient encoding and
CKKS error. The grade-ten tree uses one shared square and five
other ciphertext products, with four dropped levels and ten
individual rescale calls in this schedule. The exact
recomposition bound concerns the supplied real factors.
Ciphertext errors and integer scalar quantization need their own
observed or certified error envelopes.
[Factor preparation and scale recurrence](../../experiments/quantized/stories_ffn_factored_test.go)

## Receipt replay

I used Python 3.12.10 and NumPy 2.3.5 on macOS ARM64.
With the three pinned captures in the paths used by this batch,
run the interval-controlled calculator and exact witness replay.

```sh
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1
python3 -m experiments.stories_ffn_interval calibrate \
  .check/b050/stories260k-ffn-trace.json .check/b051/fresh/stories260k-ffn-trace.json \
  > .check/b052/profile-replay.json
python3 -m experiments.stories_ffn_interval evaluate \
  .check/b050/stories260k-ffn-trace.json .check/b051/fresh/stories260k-ffn-trace.json \
  .check/b052/fresh/stories260k-ffn-trace.json .check/b052/profile-replay.json \
  > .check/b052/transfer-replay.json
```

The independent check reproduces admission to the encrypted
benchmark under these model gates. Runtime, actual key costs,
and encrypted accuracy of the real-output arms belong to
the separate experimental review.
