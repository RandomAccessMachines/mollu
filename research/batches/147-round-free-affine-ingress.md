# Batch 147 · Round-free weighted affine ingress

Freeze one profile at `88b590e9a2ea48dadcecbb78a74c1d078ce7529f`
with the B145 affine implementation as the working-tree baseline.
Use the same Stories260K checkpoint, B102 table, nominal signed
half-bin chart and binary64 target construction as B144. Preserve
the `1/2000` maximum absolute feature-error gate over all 512²
ordered token pairs and 64 terminal features.

Let `β = word >> 37`, `G = round_even(word / 2^31)` and
`H = G − (64β + 32)`. Require `H ∈ [-32,32]`. The parent chart
row is `floor(β/2)` and the affine approximation in `θ = H/32`
has real coefficients `C₀ = b₀ + b₂/2` and `C₁ = b₁ + 3b₃/4`
as in B144. Set `A₀ = round_even(2^15 C₀)` and
`A₁ = round_even(2^10 C₁)`. Let `U,V` be the two F13 projected
unaries and `D = U − V`. Compute the per-head F28 numerator

```
(U + V) * 2^14 + D * (A₀ + A₁ * H).
```

The denominator is `2^28` for the exact sum over eight heads.
`A₀` encodes the constant and `A₁ H` encodes the slope term at
the same F15 scale. The value product uses the integer `D`
directly. Ingress still rounds the public-contract gap and
unaries as before. This removes `round_even(DH/256)` from
the weighted operands. It leaves both BGV rescales in the
proposed execution schedule.

Run this fixed profile once. Count failures against the
exact threshold, preserve a rational peak witness and exact
centered extrema, and compute the least splitting prime for
the observed interval at `N=16,384`. Bind the scan to the
checkpoint, B102 and B144 artifacts, source and environment.
A gate failure closes this profile. A pass supports a finite
plaintext prescreen, with encrypted acceptance subject to
fresh phase and accuracy diagnostics. The earlier occupied
B132 sample at F28 and its failing F27 counterpart motivate
the budget. Neither decides the full grid.

## Proposed packed execution

Keep the B145 head-fast coordinates `h+4q+128g` with
`g=2i+k`. The low selector and Q2 lookup are unchanged in
shape. The high selector has one nonzero row at `i=I//16`,
where `I=β+256`. Its even grade carries one and its odd grade
carries the signed `H` there. After the selector product,
relinearization, rescaling and full high-row fold, the two
parities carry `A₀` and `A₁ H`. A `+128` rotation and add
replicate their sum in both parities. One Q1 encrypted `D`
product, relinearization and rescaling precede the mean and
the existing head sum, mask and terminal broadcast. The
issuer still prepares the two selectors, `D`, and the encrypted
mean. Encrypted extraction of those inputs is outside this cut.

For a unit mask scale `d` in the selected field, the intended
BGV scale factors are `q₂ mod t` on the high operand and
`q₁ d⁻¹ mod t` on `D`. The coefficient fold is at scale one.
After the value rescale, the ciphertext and mean both carry
`d⁻¹`. A mask at scale `d` restores output scale one. This is
field-scale bookkeeping. The new modulus needs a valid mask
lift, and the magnitude of `H`, table values, phase errors
and lowering conventions must be checked in the actual backend.

At unchanged Q/P limb counts and key levels, the modeled
schedule uses 19 Galois actions, two encrypted products,
two relinearizations and two rescales. In the B145 native
format the bank remains 15,206,526 B and one Q1 request
ciphertext of 524,622 B disappears. The resulting 2,360,648 B
request and 262,462 B reply give 2,623,110 B per packet.
These are shape forecasts conditional on the same limb counts,
with no claim about noise headroom, key-exposure equivalence,
compression or CPU time. Packed selection and fixed-point
inner products are established techniques. This experiment
tests their specific cost and accuracy trade-off on the cut.

[B144 affine grid](144-bin-local-affine-grid.md) ·
[B145 native baseline](145-encrypted-affine-cut.md)

## Outcome

The fixed F28 profile failed on 60 of 16,777,216 features.
The exact peak is `12582091971687/18014398509481984`, outward
rounded to `0.0006984464102459121`. The witness is pair
`(284,269)`, feature 20, with numerator `61,202,280`.
The B144 F25 arithmetic at that same coordinate gives error
`0.00017431296641351457`. On the same fixed unaries and gap,
the exact affine line gives signed error `0.00024348374345212198`.
The F15 constant rounding adds `0.000015513395055677393`
and the F10 slope rounding adds `0.00043944927173811266`.
These terms come from summing `D/2^13` times each coefficient
error, with the slope weighted by `H/32`. The slope lattice
accounts for most of the failed coordinate's error.

The centered extrema are `[-383,103,819,294,223,872]`. They
require `t≥766,207,639`, above B145's `95,813,633`. The first
degree-16,384 splitting prime is `766,836,737`. That prime
addresses centered width. The approximation failure closes
this profile before native execution. The key and packet
sizes above remain conditional shape counts.

One single-threaded scan ran on macOS ARM64 with CPython
3.12.0 and NumPy 2.3.5. The signed integer calculation stays
strictly below `2^53`, so conversion and scaling are exact.
The error enclosure moves outward one binary64 step after the
rounded subtraction. Near the threshold, the scanner uses
rational comparisons. The lightweight replay independently
rebuilds the table from five cubic evaluations, checks the
exact extrema and error witnesses, and confirms the prime
with a separate primality test. It checks the archive rather
than rescanning the grid.

```sh
env OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 \
  uv run --no-project --offline --with 'numpy==2.3.5' \
  python -B -m experiments.stories_bin_local_round_free_grid \
  --checkpoint ../prune-fhe/build/session-v2/assets/stories260K.bin
python3 -B -m experiments.stories_bin_local_round_free_grid --verify
```

[Exact grid receipt](../../benchmarks/batch-147-bin-local-round-free-grid.json)
