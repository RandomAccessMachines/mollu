# Batch 072 odd-stride layout with ordinary encrypted output

Frozen on 2026-12-03 KST at source base
`a10add3f5b217256def28cb28dea48dd3d994d9b` before screening the
odd-stride schedule. The negative [Batch 071 scale split](071-ordinary-striped-return-screen.md)
motivates recovering canonical slots without a second plaintext product.
Retain the B070 inherited ordinary input, Q/P, N=16,384, 8,192 slots,
pretrained Stories260K weights, complex-step degree-eight schedule, and
canonical 64-feature output at level zero and scale `2^34`. The primary
comparator for any later encrypted campaign is the B070 diagonal
implementation with the same externally available input and output.

## Construction

Place the 172 hidden rows at anchors `33j`. Use a 32-term window
starting at each anchor, with one zero between consecutive windows.
In physical slot `s=33j+i`, `0≤i<32`, set the first weight to column
`s mod 64` and the second to column `(s+32) mod 64`. One input rotation
by 32 and five rotate/add steps by `1, 2, 4, 8, 16`, followed by the
unchanged rescale, produce the intended gate at every anchor. Any
32 consecutive residues modulo 64, together with their translates by
32, occur exactly once in these two windows. The remaining slots can
contain arbitrary gate values.

For feature `k` put `u(k) = 33k mod 64`. Group hidden rows by consecutive
blocks of 64 and use a single W2 down map from `33(64g+j)` to
`33(64g+u(k))` with coefficient `W2[k,64g+j]`. The three output groups
fit because `3·64·33 = 6336 ≤ 8192`. Every diagonal shift is
`33(j-u(k))` modulo 8192. The destination residue modulo 64 equals
`k` because `33² ≡ 1 mod 64`. Preserve the full standard operand scale
`Λ = 2^34·q[1]/hScale`, late real extraction and one W2 rescale. Then
perform seven successive level-zero rotate/add steps at
`64, 128, 256, 512, 1024, 2048, 4096`. Their expansion visits every slot
in the input slot's modulo-64 residue class once. All partials for the
desired feature add together and all 8,192 output slots carry the
ordinary repeated vector. This uses no extra masking depth.

For W2 baby-step giant-step, partition signed abstract offsets
`δ=j-u(k)` by Euclidean division `δ = Wq+r`, `0≤r<W`. Apply baby
rotations `33r`, mask rotations `-33Wq` at preparation, and giant
rotations `33Wq`, all reduced modulo 8192. This follows
`R_G(R_(-G)(m)·R_B(h)) = m·R_(G+B)(h)` with `G=33Wq` and `B=33r`.
Compare against the pinned stock and best stock power-of-two BSGS
widths on physical offsets. Fixed-step BSGS, arbitrary-stride packing,
and rotation reductions are established. The tested difference is the
coprime row stride and W2 destination relabeling that jointly preserve
the two-plane inherited projection and restore ordinary addressing
using a level-zero sum. Novelty remains provisional.
[Rotom §6](https://opencryptology.org/2025/1319/versions/20260428T172000Z.pdf#page=8) · [Fhelipe layout reductions](https://doi.org/10.1145/3656382) · [HELiKs row packing](https://escholarship.org/content/qt30q2b7x0/qt30q2b7x0.pdf#page=7)

## Frozen screen and acceptance

Use the same fixture hash and rows as B071. Verify all 64 residues, all
row windows, preservation of every nonzero W2 source coordinate, and
the full-slot ideal result versus the independent dense FFN. Check
exact diagonal, abstract BSGS, and stock BSGS agreement with deterministic
nonzero integer garbage at non-anchor slots. Enumerate power-of-two
widths `1…4096` for stock physical BSGS and `1…128` for the abstract
coordinate. Record nonidentity baby and giant rotations, cap-aware union
with the six top-level shifts and seven level-zero folds, and raw
coefficient payload for the same native one-P singleton keys by cap.
Keep conjugation and the common relinearization key separate from
rotation counts. Prefer lower W2 rotation count, then fewer W2 giant
rotations, then smaller width within each family. Report the actual
pinned stock `LogBabyStepGiantStepRatio=1` choice alongside the exact
roster minimum. The static counts describe the key plan.

Use the B071 canonical floating embedding to quantize both top-level
weight operands at `q[6]` and the 127 W2 diagonals at `Λ`. Evaluate
the same 32 public rows as two cohorts with one frozen configuration.
Check all physical slots against the dense reference. Retain the
existing `5e-4` maximum complex accuracy gate and 5% aggregate/15%
maximum row original-model relative gates. Record projected gate and
off-anchor W2 error. As in B071, encryption, switching, ciphertext
rescale and activation-coefficient rounding remain outside this model.
Sampled success is a condition to proceed to encrypted qualification.
It supplies no uniform precision, runtime or security result.

~~~sh
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 \
  .check/b023/python/bin/python -m experiments.stories_ffn_odd_stride_screen \
  --fixture .check/b054/encrypted-fixture.json \
  --output benchmarks/batch-072-odd-stride-screen.json
~~~

## Encrypted endpoints frozen before execution

If the public screen passes, use its abstract width and the pinned
double-hoisted arbitrary-pair arithmetic for the W2 implementation.
Both arms must return the same 256-slot metadata and the repeated
ordinary 64-feature vector throughout the 8,192 physical slots.
Keep input generation, qualification, sample IDs, key block order,
warmups and full timing boundaries from [Batch 070](070-inherited-striped-ffn.md).
Retain one common encrypted input per sample and draw fresh RLWE
secret keys per paired block. Start timing after a complete 32-row
qualification bound to the same source and executable. The
diagnostic usefulness rules remain 5% lower paired server time in
at least eight favorable blocks and at least 5% lower keys or wire,
with no increase in the other. Trusted full-orbit checks occur outside
the timing campaign. The process record must bind the executable,
observations and result. With no cooperative reservation it is a
diagnostic window. The case exercises an inherited physical layout
using fresh test encryption of the query. A predecessor ciphertext's
accumulated numerical error is a separate application question.

## Frozen formal targets

Added on 2026-12-03 KST before Lean development. Use natural
indices with the positive rotation convention. Cyclic execution
instantiates `f` by wrapping each index modulo the physical orbit
size. The first theorem identifies the exact sum at each slot. The
second checks the output placement for every group and feature.

~~~lean
def fold {R : Type*} [Add R] (period : ℕ) : ℕ → (ℕ → R) → ℕ → R
  | 0, f, s => f s
  | t + 1, f, s => fold period t f s + fold period t f (s + period * 2 ^ t)

theorem fold_eq_sum {R : Type*} [AddCommMonoid R] (period t : ℕ)
    (f : ℕ → R) (s : ℕ) :
    fold period t f s = ∑ i ∈ Finset.range (2 ^ t), f (s + period * i)

theorem odd_stride_residue (g k : ℕ) :
    (33 * (64 * g + (33 * k) % 64)) % 64 = k % 64
~~~

## Public screen outcome

Integer projection, W2, and residue reduction checks passed. The
independently implemented dense FFN calculation and the ideal slot model
agreed within `3.56e-15` in both cohorts. The public operand-quantized
maxima were `1.574e-6` on calibration and `1.216e-6` on holdout against
the `5e-4` gate. Both original-model-relative gates passed as well.
Measured within the slot model, the largest off-anchor W2 leakage was
`2.441e-7`, and its accumulated contribution after the seven sums was
`9.352e-7`. This supports encrypted qualification at the unchanged
precision contract.

| BSGS family and width | W2 baby | W2 giant | Rotation key IDs across the workload | Raw rotation payload |
|---|---:|---:|---:|---:|
| Pinned stock, 64 | 63 | 65 | 129 | 267.5 MiB |
| Minimum rotations in stock roster, 1 | 0 | 126 | 139 | 276.5 MiB |
| Minimum rotations in abstract roster, 16 | 15 | 7 | 35 | 120.5 MiB |

Counts include the level-zero fold and top-level projection keys in the
cap-aware union. Conjugation, relinearization, headers and working
buffers are outside these coefficient-payload figures. Width 16 and
width 8 tie on W2 rotations. Width 16 follows the frozen giant-step
tie rule. The comparison is of modeled key plans for the same
odd-stride layout.
[Oracle](../../experiments/stories_ffn_odd_stride_screen.py) · [Raw observations](../../benchmarks/batch-072-odd-stride-screen.json)
