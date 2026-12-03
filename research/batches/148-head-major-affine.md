# Batch 148 · Head-major affine layout

Freeze at `1ea6ef84411ea3a64bb9dd66d4cd7a3259ad454f`.
Keep B145's F25 table, signed integer operands, 32-query
B132 payload, N=16,384, Q/P/t and `1/2000` gate. Change
only the packing, linear schedule and mask-dependent
metadata scales. The goal is to remove the terminal mask
and lower the worst observed release residual, so a wider
fixed-point profile could later remove a prepared value
product under the same model contract. The issuer still
supplies the prepared affine operands in this batch.

Within each physical row, place query `q`, grade `g` and
local head `h` at `q+32g+2048h`. The 64 grades of each
head occupy one 2,048-slot block. A stage that rotates by
`s` inside each block uses the global rotations `R_s` and
`R_(s−2048)`. On the last `s` slots of each block, choose
the second rotation. Elsewhere choose the first. The
implementation evaluates `R_s x + M_s(R_(s−2048)x−R_s x)`
with the second rotation composed from the first and
`R_−2048`. Encode each public `M_s` as a centered signed
coefficient lift in the application's ring. It acts by
direct ring multiplication and preserves the field scale.
This is the established rotate-and-mask construction.
[Halevi–Shoup, Eq. 21–22](https://shoup.net/papers/helib-design.pdf#page=15)

The two ordinary lookup actions are `+64` and `+256`
at Q2, using three iterative babies and three giant
steps with the existing signed table diagonals. Fold the
selected coefficients at Q1 with three local `+64` and
three local `+256` rotations, then double with local
`+1024`. The second Q1 value product takes local `+32`.
The identifier `−2048` also serves the Q0 head sum. Its
combination with global `+4096` and the row exchange sums
every head at every output position. The final ciphertext
has no head mask or extra release broadcasts. Preserve
mean and output at field scale one and prepare the Q1
weights at scale `q1 mod t`. The external F25 denominator
is unchanged.

The composed schedule predicts 31 Galois actions and
14 public wrap selections. Seven rotation keys are
needed at caps Q2 for `64,256,−2048`, Q1 for `32,1024`
and Q0 for `4096` and row exchange. Charge the usual Q2
relinearization. Native wire prediction is a 16,779,406 B
bank and unchanged 2,885,270 B request and 262,462 B
reply. There is a different joint Galois transcript
despite unchanged numeric bases and source distribution.

Check one warmup and one occupied packet on four fresh
keys against the independently reconstructed slot hashes.
Record the accepted residues and centered coefficient
phase differences at every lookup step, coefficient fold,
weight product and release boundary. Include a fresh
B145 head-fast control under the same basis for each
block. Use all four blocks to determine whether the
masks moved into the lookup and fold destroy accuracy.
If any target gate fails, retain the first failed stage
and omit latency ranking. If all pass, compare four fresh
AB/BA paired blocks as a separate diagnostic campaign.
Advance the new shape toward a wider field when the
maximum terminal residual across both packets and all
four pilot blocks is at most one tenth of the control
maximum and the paired median CPU ratio stays within
1.05 of the B145 control. Match all ciphertext error and
wire conventions before an online timing claim.

[B145 control and reproduction](145-encrypted-affine-cut.md) ·
[B147 wider field requirement](147-round-free-affine-ingress.md)

## Outcome

The independent slot simulation reproduces the B145
terminal numerators and agrees with direct within-block
indexing at every wrap. The encrypted schedule passes
the three babies and the first partial Horner sum, then
fails all 16,384 slots at `giant_2` on all eight packets.
The earlier phase residual is at most `5.51e40`. The
first failing giant reaches `1.09e50`–`1.61e50`, above
the sufficient Q2 margin of `4.00e45`. The B145 control
passes all eight packets at the same moduli. The assigned
masks have centered coefficient L1 norms from about
`4.98e10` to `9.81e10`. The run verifies the forecast
16,779,406 B bank. The repeated-mask schedule is rejected
at this profile. No timing arm ran.
[Raw native pilot](../../benchmarks/batch-148-blocked-affine-raw.json) ·
[Independent slot oracle](../../experiments/stories_blocked_affine.py) ·
[Direction change](149-sheared-affine.md)
