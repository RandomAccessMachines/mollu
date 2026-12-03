# Independent review of Batch 220

I verified the exact pinned B154/B132 fixture, source
`b0a3d4eb2df7b0402ffbb3668e92733db85e5a46` and final
native binary digest against receipt
`eb7c90633df08497daec0c83b8b10e334b8c1ca480ee6461afc865d5df8d8174`.
The first execution exposed a diagnostic reconstruction
bug. The repair captures the newly allocated bigint CRT
results before saving carrier errors. The later strand
fix reduces the shifted monomial power modulo the double
cover of the physical ring. I independently found the
boundary at logical shift −1 and output strand 0. Its power
1024 is congruent to zero in the degree-512 ring and is
outside the original table's indices. The final source
contains a focused regression. [Original diagnostic](../../benchmarks/batch-220-protected-carrier-diagnostic-failed.json) ·
[Native source](../../experiments/quantized/stories_protected_carrier_test.go)

The executed path starts at freshly encrypted F20 Q/K
operands. It performs the B163 fused dot and trace, the
paid dense-to-sparse switch, the projected small-modulus
switch and the 687-coordinate protected rotation. The
short secret is used to issue the selector rows and check
the realized address. The actual blind rotation takes its
public body and mask offsets and the issued keys. The
trusted address chooses the reference only. The readout
filter covers all 233 public chart entries for its head.
The independently encrypted F13 difference is the native
value operand. The gain and intermediate outputs are
derived from the rotated encrypted state.

The actual rounded addresses are 5,764 and −773, inside
the individual B201 intervals [5,704,5,830] and [−834,−709].
I rebuilt both gain charts with a separate exact rational
exponential enclosure. The selected readout signs match
the interleaved negacyclic ring. Its maximum bound
`||G||₁ · max|η_carrier|` is 31,969,205,613,894,292,
below the centered qP midpoint. This removes an earlier
representative carry from the explanation of the sampled
outputs.

The stock BGV tensor creates the **t-scaled** high phase
`(P·J+Gη)(D+tη_D)`. Holding the actual integer lifts,
lower the three components and divide the exact corrected
phase by P. Terms from the key-switch residual and the
known fresh value noise are multiples of t in the final
decoder argument. The unaligned contribution satisfies
`δ mod t = P⁻¹ (Gη)_0 D mod t`, as in the conditional
divisibility lemma. A nonzero residue here changes the
answer even for an in-range argument.
[Conditional theorem](../../Mollu/SharedGainAlignment.lean)

I independently recalculated all 16 field outcomes, the
pre/post relinearization residues and both signed CRT
pairs. Every result was wrong with no q wrap. The largest
argument magnitude was 1,973,727. In the first t=193
case, the expected 58 becomes 18, a difference of 153 mod
193, exactly the local correction. The first head's two
signed CRT terms are 71,432,060 and 22,029,990 in the
reference and −5,458,196,891 and −6,368,106,210 in the
actual result. This is an executed alignment failure on
the prepared two real lanes, separate from the coarse
approximation and its conditional precision budget.

The actual serialized key inventory is 37,838,752 B,
including 33,888,336 B for the selector rows. These
publish short secret bits and their products with the
degree-512 receiver secret under qPR, together with the
upstream bridge, trace and source relin keys and the
receiver qP relin key. The source key is IID uniform
ternary, the same-ring bridge target and degree-512 receiver
are fixed signed weight 32, and the projected 687-coordinate
block-binary source has weight 182 in this draw. The qPR
modulus is about 149.356 bits. This inventory is a correctness profile
with joint security and efficient packed assembly still
open. Two rotation-only process CPU readings are
1.474820 and 1.462232 seconds. Straight serial
replication gives 375.943 seconds for 256 rotations under
that model. It is a diagnostic cost stress with a smaller
boundary than B168's full projection.

I reviewed the actual replay artifacts and recomputed the
model checkpoints using CPython 3.12.10 on macOS ARM64.
The native correctness execution used Go 1.25.2 and
Lattigo v6.2.0. The exact archive replay passed.

```sh
python3.12 -B -m experiments.replay_protected_carrier --verify
```
