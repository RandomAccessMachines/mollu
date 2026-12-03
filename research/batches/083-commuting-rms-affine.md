# Batch 083 reduce critical Q depth by commuting RMS scales with linear maps

Freeze the scheduling identity and comparison before encrypted tests.
In each Stories260K position-zero RMSNorm, the learned per-feature
weights belong to the following public map. The remaining inverse-root
factor `r` is a scalar repeated at all physical slots. Therefore
`A(r*x) = r*A(x)` in the exact layer. For the second normalization
the same identity applies to the complex paired W1/W3 map. Start the
public map on a deeper-trimmed copy of the original encrypted vector
while the inverse root is evaluated on a separate branch, then
multiply the aligned outputs. Use the same fitted functions, raw
embedding, and ordinary output as Batch 082. The publication and
qualification ledger separates a changed Q basis from shared input
ciphertexts in the fixed-basis Batch 082 comparison.
[Native predecessor baseline](081-composed-layer-qualification.md) · [Matched basis comparison](082-matched-first-layer-special-basis.md) · [EncryptedLLM](https://proceedings.mlr.press/v267/de-castro25a.html)

Use the first 18 primes of the original quadratic-mapping chain from
Batch 075, replacing Q17 and Q11 with `71468187649` and `87961108481`
respectively. Keep N and default scale fixed. Use the two-prime basis
from Batch 082 if it qualifies. From level 17 the first inverse root
ends at 12, while `A` takes a view at level 13 down to 12, and the
joint product consumes Q12 to return the attention residual at 11.
The second inverse root ends at 6. Apply W1/W3 to a residual view at
7 to put both terms at 6, then multiply to place the original complex
gate at level 5. The degree-eight gate plus ordinary quotient W2
retains the existing level-zero output and final residual addition.
For `S=2^34`, the affine branch returns at `S/64` and the inverse
root at `64*q`, where q is removed by the joint product. The product
then returns to `S` at the original interpretation.

Validate the drift of both inverse scalars, the attention residual,
the original complex gate, the FFN and final residual on the eight
qualification tokens. Keep the `5e-4` physical-fidelity and original
model gates. Charged cost includes the two differently positioned
affine maps and the realized cap unions. At fixed ring degree the
shorter input chain removes two coefficient limbs from each input
component. Timing and joint security are empirical and separate from
this exact depth and wire prediction. Preserve failures and compare
timing only to a passed matched basis in Batch 082.

## Frozen Lean targets, 2026-12-03 KST

For one output row, `rOut` is the inverse-root value available at
that output and `rIn j` is the value at the input slot contributing
through column `j`. In exact slot arithmetic the ordering difference
depends on their signed differences. In particular, a common
displacement to every inverse-root value cancels in the difference.
The weighted norm estimate uses only those slot differences.
The statements apply to decoded slot operands. Backend rounding and
the validity of the norm approximation require separate evidence.

Freeze these interfaces in namespace `Mollu.CommutedRMS`, with arbitrary
`{I K : Type*} [Fintype I] [NormedField K]`.

```lean
def rowDifference (a x rIn : I → K) (rOut : K) : K :=
  rOut * (∑ j, a j * x j) - ∑ j, a j * (rIn j * x j)

theorem rowDifference_eq_sum (a x rIn : I → K) (rOut : K) :
    rowDifference a x rIn rOut = ∑ j, (a j * x j) * (rOut - rIn j)

theorem norm_rowDifference_le (a x rIn : I → K) (rOut : K) :
    ‖rowDifference a x rIn rOut‖ ≤ ∑ j, ‖a j‖ * ‖x j‖ * ‖rOut - rIn j‖

theorem rowDifference_add_common (a x rIn : I → K) (rOut c : K) :
    rowDifference a x (fun j => rIn j + c) (rOut + c) = rowDifference a x rIn rOut
```

Use the same basis in both arms, two P primes if both Batch 082
qualification banks pass and one P prime if only that bank passes.
Qualify the two schedules on the Batch 082 eight-token roster under
two fresh, paired ternary-secret draws. Lift the realized coefficient
secret into each Q chain. Encrypt the same public reference row
separately for each distinct chain. Use the two resulting packet hashes
within each pair and check input immutability. For the deeper schedule,
retain the existing eight checkpoints. For the commuted schedule, check
both energies, both inverse roots, the attention residual, the complex
gate, FFN output, and final residual. All must pass on every measured
physical slot before timing.

If eligible for diagnostic timing, reuse the four-disjoint-block
roster, alternating order, one request warmup per arm and key draw,
metric boundaries, and practical thresholds of Batch 082. The
candidate reduces Q depth and wire bytes. Its evaluation bank may also
change because keys use the largest actual consumer prefix. Count
the prepared diagonals, native serialized bank, and exact QP product
for each arm. A different Q basis and independent ciphertext noise make
this a same-workload comparison without a same-ciphertext claim.

## Decision before target-ring execution

Both Batch 082 banks passed through the complex gate on all sixteen
requests. Both failed the final-layer tolerance on one request. This
blocks the planned timing comparison. Run one untimed two-draw screen
with the one-P exposure and the unchanged error gates in both arms.
This tests whether the shorter chain still realizes the intended
depth through the complex gate and locates the first downstream error
in either schedule. The failed deeper run is a diagnostic control.
That control cannot establish a practical latency ranking.

## Outcome

The one-P short schedule realized its level-five gate, and the
exact capped banks serialized to 2,028,019,902 and 2,301,707,262
bytes for commuted and sequential. Total native wire fell from
11,010,988 to 9,962,380 bytes. The shorter schedule requires one
extra prepared limb on each W1/W3 diagonal. Its largest QP falls
from 749.413 to 681.414 bits under the same P. These are storage
and exposure properties of the deployed representations.
[Replayed inventories](../../benchmarks/batch-083-commuted-layer-replay.json)

The sequential control passed 15 of 16. The commuted arm passed
zero of 16 at the unchanged `5e-4` physical gate. Its first
failure was the attention residual on thirteen requests, the
packed gate on one, and FFN on two. Its first inverse-root
error remained below `2.619e-5`. The worst attention-residual
and final physical errors were `6.792e-4` and `3.400e-2`.
The native wire-length assertion in the initial attempt omitted
32 bytes of limb headers and stopped before evaluating any layer.
After correcting that assertion, the diagnostic completed both
draws and reported the precision failure. The console's NaN for
the candidate's aggregate came from an empty release cohort.
The recorded failures are finite per-slot deviations.
[Interrupted process](../../benchmarks/batch-083-commuted-layer-wire-assertion-process.json) · [Full encrypted receipt](../../benchmarks/batch-083-commuted-layer-qualification.json) · [Independent review](../reviews/batch-083-independent.md)

The exact algebra and its weighted perturbation bound survive.
The frozen scale split and its short deployment fail this input
contract. The current sequential candidate also needs FFN
attribution before further performance comparison.
[FFN attribution](085-full-layer-error-attribution.md)

## Reproduction

```sh
mkdir -p .check/b083
(cd experiments/quantized && GOMAXPROCS=2 go test -mod=readonly -p=1 -c -o ../../.check/b083/quantized.test)
python3 -m experiments.run_stories_ffn_inherited 083 qualification --basis one_p
python3 -m experiments.stories_commuted_layer_replay --failure --check-current-sources \
  | diff - benchmarks/batch-083-commuted-layer-replay.json
```
