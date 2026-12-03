# Batch 101 public threshold selection for categorical modulus switching

Frozen 2026-12-03 KST at `1b6d2f2` before the exact implementation
and finite runs. Batch 100 met both measured feature budgets and
missed the ten-step address gate once. Compare ordinary half-up
switching, nearest-mask rounding with mean compensation, and a
public mask-dependent threshold per block. Retain the source words,
categorical key law, and target modulus of the direct cubic path.
[Fresh mask gate](100-cubic-fresh-masks.md) · [Pinned key sampler](https://github.com/sp301415/tfhe-go/blob/1aaad14d98de/math/csprng/binary_sampler.go#L54-L68)

## Frozen claim and exact screen

In coarse exponent units the phase is `β + Σ_b x_{b,J_b}`
modulo 2,048. Each independent `J_b` is uniform on the five states
of a block, with `x_{b,0}=0` and four real mask entries. Write
`R(z)=floor(z+1/2)`. Ordinary switching rounds all coordinates
independently. For the two compensated methods, first choose integer
lifts `k_{b,i}` of the mask coordinates, set `e_{b,i}=k_{b,i}−x_{b,i}`
and `μ_b=Σ_i e_{b,i}/5`, then emit

```text
mask_i = k_{b,i} − k_{b,0}
body   = R(β − Σ_b μ_b) + Σ_b k_{b,0}.
```

Fixed mean compensation uses `k_{b,i}=R(x_{b,i})`. The proposed
method minimizes `Σ_i (e_{b,i}−μ_b)^2` over all integer lifts per
block. The frozen claim is that a common cut on the fractional parts
attains this minimum, so the conditional variance of the *centered
mask contribution* is at most that of fixed mean compensation. The
full compensated rounding error is one body rounding residual of
absolute value at most `1/2` plus the centered mask contributions.
This objective does not order individual errors, every tail, or end
to end accuracy. A strict pointwise regression would not refute the
variance claim.

With low-word step `D`, normalize `k_{b,0}=0` and enumerate cut `D`
followed by distinct positive residues in descending order. At cut
`t`, lift each coordinate with residue at least `t` toward its ceiling.
Keep the first minimum so ties are deterministic. The exact score on
integer residual numerators `E_i=D e_i` is `5Σ_i E_i²−(Σ_i E_i)²`.
Verify the cut against a separate exhaustive lift search on every
four-entry residue block of step `D=8`, allowing each nonzero state's
integer adjustment in `{-1,0,1,2}` after removing the floor of its
coordinate. Verify the body identity and modular word handling on
two-block inputs with ties, integer parts and near-wrap words.

Simulate 2,048 paired masks at `D=2^53`, 205 blocks, with public
Python `Random(0xB101)` words and independently chosen categorical
states. Use the public 54-gap Batch 097 fixture in cyclic order.
Set the body to encode the exact clear phase modulo `2^64`, with
zero input error. Preserve the displacement histogram, exact sums
of squared errors, conditional variance sums and paired ten-step
misses. This screen concerns modulus switching in the stated model.
The native encrypted test, input cryptographic noise, security,
output lane errors, round-off in any bridge and CPU overhead are
separate. No claim of a guaranteed address window is frozen.

The fixed compensation uses the known mean adjustment for the
backend's plus-mask convention and categorical mean `1/5`. The
per-mask objective is the intrinsic squared-distance mean on a
circle, for which sorted cuts are known. Related TFHE work uses mean
compensation with late rounding and chooses rounding modes for
divisibility during sorted bootstrapping. The provisional change
tested here is the categorical variance-minimizing choice at each
public mask with the same rotation bank. A literature-wide novelty
claim would require more comparison.
[Mean compensation and late rounding](https://doi.org/10.46586/tches.v2026.i1.82-104) · [Block-binary bootstrapping](https://eprint.iacr.org/2023/958) · [Circular squared-distance means](https://arxiv.org/abs/1108.2141) · [Sorted bootstrapping](https://eprint.iacr.org/2025/2214)

## Why the common cut suffices

For any integer lifts `k_i`, minimize `Σ_i(k_i−x_i−c)^2` over a real
center `c`. The minimizer is the mean residual. The joint minimum
can be found in the other order. For a fixed center, each independent
integer minimizer is `k_i=R(x_i+c)`. Uniformly taking the upper lift
at an exact tie preserves this fixed-center minimum. The resulting
sum of squared distances to the integer lattice is continuous and
one-periodic as a function of `c`, so it attains a minimum. Replacing
the chosen center by the mean residual of those lifts can only
decrease the sum, and the joint minimum proves equality.

Write `c+1/2 = q+u` with integer `q` and `0≤u<1`. State zero has
lift `k_0=q`. Subtracting `q` from every lift preserves the score and
gives `floor(x_i) + 1{frac(x_i)≥1−u}`. The threshold lies in `(0,1]`.
The finite residue candidates represent every resulting lift pattern.
Grouped equal residues also implement the uniform handling of ties.

For `D=2^53`, the exact integer sweep can avoid squaring raw words.
From `S=Σ_i E_i`, switching `c` equal residues `r` from floor to
ceiling changes the score by

```text
D * (−2c(5r + S) + c(5−c)D).
```

Compare accumulated changes after dividing by the positive `D`.
For the four coordinates this accumulator is bounded in magnitude
by `88D`. The body calculation can keep `b>>53` outside the division
and round `(5*(b mod D)−Σ E_i)/(5D)` once. The whole correction sum
is less than `820D` in magnitude. A signed 64-bit numerator suffices
and the integer division after adding a half must implement floor.

The emitted phase subtracts one virtual lift per block in the
selected mask and adds all those lifts to the body. Its exact error
in the lifted coordinates is

```text
R(β − Σ_b μ_b) − (β − Σ_b μ_b) + Σ_b (e_{b,J_b} − μ_b).
```

The selected mask terms are independent and centered under the
declared independent categorical key law for a fixed mask. Their
total variance is the sum of the per-block variances. The body
rounding term stays within half a step. For a constructed packet
that term can be correlated with the selected states through the
body. The proof orders only the centered mask variance, with the
key law conditioned on the mask alone, and does not assume a
posterior key law after conditioning on the body and public key.
It uses the same mask dimensions, same block-key bank and same
number of rotations. Sorting four residues and the extra body
adjustment are real preprocessing work.

## Exact and simulated outcomes

The selector reaches the independent bounded-lift minimum in all
4,096 residue blocks. It strictly improves on nearest-mask variance
in 1,368. With step 8, residues `(0,0,1,4)`, body zero and state 4,
the centered variance numerator drops from 76 to 60, while the
selected address displacement moves from zero to −1. This certifies
a pointwise regression even after a strict variance improvement.

The full-word fixtures check all 25 state pairs for each packet.
The two blocks of half ties at body zero force the adjusted body
to −1 for fixed mean compensation, encoded as 2,047, and to +1
for the adaptive cut. Thus the receipt exercises true negative floor
division as well as input words at the wrap boundary.

| Method | Raw phase mean squared error in steps² | Worst absolute coarse displacement | Ten-step misses |
| --- | ---: | ---: | ---: |
| Nearest | 13.83974 | 14 | 10 |
| Mean compensation | 11.23403 | 12 | 3 |
| Adaptive cut | 8.94712 | 11 | 1 |

The adaptive centered mask variance sums to about 0.778012 of the
fixed-mean result on these masks. It resolves all three fixed-mean
misses and introduces one new miss. The simulation preserves that
failure even at zero input error. These public draws provide evidence
for a paired native test and leave the predeclared address gate intact.
[Exact receipt](../../benchmarks/batch-101-categorical-rounding.json)

```sh
python3 -m experiments.stories_categorical_rounding \
  --verify benchmarks/batch-101-categorical-rounding.json
```

The accompanying Lean targets isolate the integer variance
increment and the two signed phase identities. The search
optimality proof remains the separate real minimization
argument above. [Frozen Lean targets](101-categorical-lean-targets.md)
