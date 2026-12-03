# Batch 086 separable attention for two private tokens

Freeze on 2026-12-03 KST at `8083cb2` before evaluating ranks on the
pinned checkpoint. The previous token `u` and current token `v` are
private and independently provided by clients that can prepare unary
features and encrypt under a common key. The model and vocabulary are
public. This workload includes the position-one two-key attention and a contract
for an encrypted RMSNorm and FFN successor. A token produced inside
encryption needs an additional unary lookup protocol. The terminal
coefficient layout from Batch 077 does not provide that protocol.
[Grade projection decision](084-grade-projected-continuation.md) · [C reference](https://raw.githubusercontent.com/karpathy/llama2.c/350e04fe35433e6d2941dce5a1f53308f87058eb/run.c)

For each head use its actual GQA K and V, rotate only the current
position, and define `g(u,v)` as its previous-minus-current attention
logit. Write `S(u,v) = sigmoid(g(u,v))`. With `L` and `R` from a
truncated SVD of the public gate matrix, approximate the context by
`V(v) + Σ_j [(L_j(u)V(u))R_j(v) − L_j(u)(R_j(v)V(v))]`.
Use the balanced factor gauge with `sqrt(sigma_j)` in each factor.
Use common ranks `4,8,16,24,32,48,64,96,128` without clipping or adding
head-specific correction. Evaluate all `512²` ordered token pairs and
all 64 output features after the actual `W_O`, including the current
residual. The residual is shared and cancels in the rank error. The
candidate gate is maximum absolute error `5e-4` on these finite table
coordinates. Select the smallest passing rank and record RMS and the
worst pair at each rank. The finite public matrix may be used in full
for both fitting and evaluation. The scope is a fixed checkpoint and
these two positions. SVD optimizes a matrix Frobenius objective, so a
failure at the sampled ranks rejects the tested factors and gate.
[Performer softmax kernel factorization](https://arxiv.org/abs/2009.14794) · [THOR encrypted iterative softmax and normalization](https://eprint.iacr.org/2024/1881)

At the chosen rank use signed nearest-even fixed point. Choose input
exponents `f_A,f_B` and public projection exponent `f_W` in `8..32`.
Compare profiles by smallest sum `F = f_A+f_B+f_W`, then smaller
largest operand exponent and lexicographic order. Require that the
quantization upper bound fit the remaining attention gate after the
observed finite low-rank error. Bound each term with
`|a·δb|+|b·δa|+|δa·δb|`. Use outward dyadic operand-magnitude bounds
and exact rational arithmetic for the quantization propagation. Charge
the actual `W_O` rounding and the unary `V(v)` term delivered directly
at context scale `2^(f_A+f_B)`. Compute signed representative widths
before the projection, after attention plus the current residual, and
after forming sum-of-squares energy. Record one exact output witness
for the last two boundaries. The estimates are conditional on the raw
recorded approximation error and ideal fixed-point operations. The
energy model forms `Σ_i x_i²` at scale `2^(2F)`, then incorporates the
public width and epsilon in the inverse-root approximation. Carrying
a common score scale to the nonlinear successor postpones division.
Modular inverses alone give a field quotient, rather than nearest
integer rounding. A route that performs authenticated or homomorphic
rounding must charge its mechanism. A raw exact dyadic degree-eight
activation carries eight input-scale exponents plus its coefficient
denominator when there is no intermediate rounding. Any limb counts
from this model refer to a direct signed representation and this
scale policy. These counts do not give a lower bound for arbitrary
exact nonlinear circuits.

If no sampled rank passes, retain the smallest-error tested rank
for diagnostic width accounting with a separate `5e-4` allowance
for quantization alone. This diagnostic lacks an eligible output
contract. For a passing rank with no eligible exponents, record
the failed quantization screen. Use the actual B082 base prime
for the matched word-width comparison and hypothetical 61-bit
fields as a geometry sensitivity check. Verify the identities
on a small exact packed fixture before profiling all pairs.

Give both arms the same factorization and unary preparation allowance.
At `N = 32768`, pack feature `k` within each rank block and reserve one
block for `V(v)`; round the rank period up to a power of two. With
split BGV use both rows for the two signed branches, one multiplication
and relinearization, and a row swap plus the rank fold rotations.
Standard CKKS puts the two factors in complex lanes using
`Re[(LV+iL)(R+iRV)]`, and uses one multiplication and relinearization,
conjugation and the same rank fold rotations. Either branch can place a
one and the unary V term in the reserved rank block. A native CKKS
real extraction can defer its factor of two to public `W_O`. Both
charge the dense public projection, the residual, output layout and
successor. Keep the strongest ordinary quotient `W2` for CKKS. The
ordinary `W_O` on repeated features requires at most 64 diagonals,
which both slot layouts can support. With ciphertexts from an encrypted
selector, unary input selection and layout switches require a separate
charged design. Assume two client feature ciphertexts plus one unary
residual ciphertext in the common ingress model. Record plaintext
capacity, supported split-modulus conditions and the number of exact
plaintext CRT limbs for this scale-growth schedule. A native bank can
only be shared across CRT arms when compatible actual material and its
joint exposure are established.
[Pinned BGV parameters](https://github.com/tuneinsight/lattigo/blob/v6.2.0/schemes/bgv/params.go) · [Quotient W2](079-output-residue-quotient.md) · [Actual CKKS layer](082-matched-first-layer-special-basis.md)

Favor exact arithmetic for a subsequent encrypted experiment only if
a valid finite approximation also supplies a concrete path that saves
an online product, key switch, ciphertext, or modeled word traffic
against this CKKS control through the encrypted successor. Apply the
same public feature allowances and count all extra limbs, key
identities, layout work, and the actual output contract. Plaintext
capacity or exactness alone is insufficient. Joint security, runtime,
and a full CKKS complex error enclosure each need their own evidence.

## Decision

Close the sampled SVD branch. The eight public gate matrices
covered all 262,144 ordered pairs. Their logit gaps span about
`[-18.10,18.33]`. At rank 128, the best maximum error was
`4.86410e-3` after W_O, 9.73 times the frozen gate, despite RMS
`1.17109e-4`. The worst coordinate was previous token 425, current
token 329 and feature 20, with zero-based IDs. No sampled rank
satisfied the gate. The numerical score uses the pinned binary64
model. Its public-BOS slice agreed with the independent C sample
to `1.383e-6` through the next FFN checkpoints across eight contexts
with four distinct current tokens. That validation scope covers the
BOS slice. The full pair table is a finite mathematical-model check.
[Ranks, model fingerprints and width calculations](../../benchmarks/batch-086-two-token-rank.json)

The rank-128 diagnostic exponents `(18,20,22)` bound the separate
quantization perturbation by `4.69539e-4`. The approximation had
already failed before this perturbation. For `(u,v)=(298,292)`,
exact rational preparation and integer evaluation give odd attention
and energy words. Common exact division by two at those boundaries
would change this representation. The budgets below use signed
representatives and the actual B082 `Q₀ = 140737488486401` for the
pinned BGV requirement `T ≤ Q₀`. The alternative 61-bit fields
show geometry under a larger base modulus. Neither choice includes
ciphertext noise, a security estimate, or realized bank residency.

| Boundary | Signed bits | Split fields at pinned Q₀ | Split 61-bit fields |
|---|---:|---:|---:|
| Context upper bound | 44 | 1 | 1 |
| Attention residual witness | 62 | 2 | 2 |
| Attention residual upper bound | 69 | 2 | 2 |
| RMS energy witness | 125 | 3 | 3 |
| RMS energy upper bound | 142 | 4 | 3 |
| Exact dyadic degree-eight domain witness | 534 | 12 | 9 |

The signed energy budget uses `T>2M`. The listed three-prime product
for the actual Q₀ lies between `M` and `2M` at the upper bound, so it
also covers the nonnegative energy interval `[0,M]`. This leaves
the three-field witness and failed rank gate unchanged.
[Independent review](../reviews/batch-086-independent.md)

The energy witness uses the actual pair under the diagnostic factors.
The activation row is an independent exact domain witness for the
existing degree-eight polynomial at `1−2^-60`, with optimistic reuse
of the residual scale and no intermediate rounding. It gives the
reduced numerator width for that program. It makes no assertion
about token reachability at that activation input. Earlier exact
FFN experiments start with separately calibrated, much smaller
scales and require a new charged handoff from this attention layout.
[Existing exact FFN configuration](060-rebalanced-bgv-ffn.md)

Rank plus the unary term pads to 256 blocks. BGV uses 32,768 integer
slots and CKKS uses 16,384 complex slots in the same degree. The exact
packing check verified both folds on two features. In the modeled
online core, both use one ciphertext product and relinearization,
eight rank folds and one row swap or conjugation. Both charge the
same 64-diagonal W_O using the corresponding rotations. With the
same ciphertext limb count and direct per-field provisioning through
the energy witness, exact BGV needs nine ingress ciphertexts where
the CKKS model needs three. Variants such as centered CRT extension
or homomorphic requantization would need a separate paid path.
Coefficient-output dot products can replace the rank folds, but their
feature coordinates do not support pointwise squaring directly.
A coefficient-to-slot conversion or an alternative multiplicative
layout is part of any such comparison. There is no demonstrated
integer operation, key, or storage advantage that warrants an
encrypted trial here. Weighted approximation objectives and other
continuation representations fall outside this rejection.
[Earlier coefficient layout obstruction](077-terminal-first-layer-table.md#decision) · [Strong CKKS successor](079-output-residue-quotient.md)

## Reproduction

Reuse the pinned checkpoint and B054 capture. Run on Darwin ARM64
with Python 3.12.10 and NumPy 2.3.5 as recorded. The byte comparison
is for this numerical environment. All error, field and operation
receipts come from plaintext replay and analytic accounting.
[B054 C capture](../decisions/batch-054.md#replay)

```sh
mkdir -p .check/b086
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 \
  .check/b023/python/bin/python -m experiments.stories_two_token_rank \
  --checkpoint ../prune-fhe/build/session-v2/assets/stories260K.bin \
  --b054-trace .check/b054/fresh/stories260k-ffn-trace.json \
  --b082-qualification benchmarks/batch-082-first-layer-qualification.json \
  > .check/b086/two-token-rank.json
cmp .check/b086/two-token-rank.json benchmarks/batch-086-two-token-rank.json
```
