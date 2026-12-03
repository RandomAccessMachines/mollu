# Batch 149 · Move the completed coefficient image

Freeze at `1ea6ef84411ea3a64bb9dd66d4cd7a3259ad454f`,
after the B148 diagnostic shows first failure at the
first giant lookup shift on all eight packets. Keep the
B145 field, Q/P basis, model, input precision and `1/2000`
terminal gate. Preserve the two native lookup generators
and the native 32-row coefficient fold. Remove recursive
wrap masks. Transport only the completed coefficient image
with one shared masked linear layer at Q1.

In each row the lookup uses temporary coordinates
`p=q+32η+128g`. After the selected coefficient fold, its
output `u` has period 256 and value `C_k(q,η)` at
`q+32η+128k`. In final coordinates `p=q+32f+2048h`,
define `η=(h+f) mod 4` and `k=⌊((h+f) mod 8)/4⌋`. Then
`R_(32h)u[p]` reads `C_k(q,η)`, and `R_(32h+128)u[p]`
reads the other coefficient of that same head. The
issuer prepares both Q1 weights and the Q0 mean in the
final sheared layout. The nominal half-bin chart and all
integers from B145 remain unchanged. A fixed `f` induces
a permutation of heads, so a native head sum yields the
same terminal numerator in every logical slot.

Let `M_h` select head block `h` in both physical rows.
Share the three successive rotations of `u` by 32 and
form `d_h=R_(32h)u−u` for `h=1,2,3`. The two coefficient
vectors are `u+Σ M_h d_h` and
`R_128(u+Σ (R_−128 M_h) d_h)`. This uses six centered
signed public lifts in a single layer. Compute the two
Q1 products at the B148 scales and keep the original
relinearize-and-rescale placement. The Q0 head sum uses
`+2048`, `+4096` and row exchange. There is no Q0 mask.

Predict 20 Galois actions, split 6/11/3 across Q2/Q1/Q0,
three encrypted products and six explicit Q1 mask products.
The native rotation bank has caps Q2 `256,1024`, Q1
`32,128,4096`, Q0 `2048` and row exchange. Its serialized
prediction is 15,206,398 B with relinearization. The
2,885,270 B request and 262,462 B reply are unchanged.
Public diagonal and mask bytes are accounted separately.
The Galois transcript differs from B145.

Run four fresh diagnostic draws per arm with one warmup
and one occupied packet in each draw. Require all exact
stage and numerical gates, and report the maximum centered
terminal residual across the complete cohort versus the
B145 control. If all pass, run four fresh AB/BA timing
blocks on the same warmup and occupied packet. Match
online boundaries and leave preparation and output checks
outside the timer. Advance a new wider field only if the
maximum residual drops at least tenfold and median paired
online process CPU stays within 1.05 of B145. This tests a
less noisy release for a prepared cut and does not measure
the future cost to produce the encrypted factors.

The application-specific shear arranges the head weights
around the period of the coefficient image. Its masked
diagonal transport and shared rotations are established
primitives. [Blocked rotation precedent](https://shoup.net/papers/helib-design.pdf#page=15) ·
[Minimal-key diagonal schedules](https://www.shoup.net/papers/matmul.pdf#page=11) ·
[B148 diagnostic](148-head-major-affine.md)

## Outcome

The first native diagnostic passed through sheared
transport and failed at the weighted product. The issuer
used the global head number for parity. Adding the
second row's offset of four flipped both weight terms
there. The independent mutation reproduces every bad
weighted output digest. The first wrong slot is 8,192,
with 8,192 mismatches in each warmup and 7,620 in each
occupied packet. `TestShearedAffineSlotPull` now verifies
the intended pull and parity at all 16,384 coordinates.

The corrected attempt passes every checked intermediate.
Three of eight packets lose residues during final release,
with terminal coefficient maxima 12,429,345,890,
13,235,831,045 and 13,930,681,259 against a sufficient
margin of 12,032,958,864. Each of the five passing packets
stays below that margin. The paired B145 controls pass all
eight. The six mask lifts each have coefficient support
12,289 and centered L1 norm 294,953,374,886. In one
occupied packet the temporary residual of 18,192,611
becomes about `2.97e16` after transport, then survives
the rescale and head fold with enough residual to wrap
on release. Reject this one-layer dense transform at the
fixed profile. The 15,206,398 B bank forecast held. No
timed path ran.
[Issuer error receipt](../../benchmarks/batch-149-sheared-affine-row-parity-diagnostic-raw.json) ·
[Corrected receipt](../../benchmarks/batch-149-sheared-affine-corrected-raw.json) ·
[Monomial follow-up](150-character-affine.md)
