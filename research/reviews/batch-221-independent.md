# Independent review of Batch 221

Reusing the frozen B219 query and operand files, I independently
reconstructed the B201 guarded F17/F33 gain words with rational
exponential enclosures. The guard covers 32 queries and 64 features.
The maxima of the separate high and fine numerators and the high
numerator after adding the correctly rounded F13 skip are
1,022,956,373, 596,248,767 and 1,376,143,664. The limiting
guarded residual is `(307,479)`, feature 11, with interval
[−1,376,143,664, −1,359,269,046]. The selected three fields
`(1249,1409,1601)` give centered CRT capacity 1,408,752,720 and
margin 32,609,056. They split the 16-query subring since
each is one modulo 32. Native nonbatched decoding still
uses all N=8,192 coefficients. [Frozen protocol](../batches/221-split-residual-spec.md)

At t=1601 the universal B217 simultaneous error-box bound
for 128 gain coordinates and degree 8,192 is
31,735,920,993. A centered additional encrypted skip has
coefficient magnitude at most 800 and stock support noise
at most 19. This adds 31,219 decoder units, leaving
12,244,602,028 decoder units or 7,648,096 whole additional
phase-coefficient units. The smaller fields have more
headroom. This conditional bound retains its declared
unit phase box and charges the skip separately.
[Exact preflight](../../benchmarks/batch-221-split-residual-preflight.json)

The native receipt SHA-256 is
`d3cad441e720537061efafb80bde0b5450550bf94b3a01f9952090c4a3b19bbe`.
I verified the actual binary and fixture hashes, the
preflight pin and all 130 source digests. I rebuilt the
independent signed CRT targets and the individual field
and coefficient fingerprints for all six field/panel
operands using the inverse Vandermonde of direct query
sums. The same realized low relin key serves all six
paths. All 30 input ciphertext fingerprints are distinct.
There are 294,912 exact component quotients,
12,288 pre/post-lowering phase pairs, 6,144 skip phase
checks and 245,760 unsigned ambient words. All 2,048
projected and residual features have their exact signed
CRT integers, and all three trusted hashes match the
B219 four-field returns. Largest projection and residual
absolute errors are approximately 0.000312703 and
0.000305508. The frozen B219 split arm retains its 17 aliases. Both the
B219 four-field receiver and the fresh B221 split receiver
have zero aliases on the fixed packet.
[Native archive](../../benchmarks/batch-221-split-residual-raw.json)

Wire totals are 262,240 B for one realized relin key,
6,299,472 B in prepared QP inputs, 788,340 B for the
encrypted skip and 1,576,680 B in the evaluated two-channel
field reply. The schedule has 12 tensors and 156 limb
transforms, versus B219's four-field 8 and 104 at twice
the physical degree. This establishes prepared native
arithmetic and chained encrypted skip across one fresh
key draw. CRT and extraction here are trusted diagnostics.
Protected gain production, selective release, the next
nonlinear operation and matched security and performance
require separate evidence.

The exact archive replay passed on CPython 3.12.10 and macOS
ARM64. The native archive records Go 1.25.2 and Lattigo v6.2.0.

```sh
python3.12 -B -m experiments.replay_b221_split_residual \
  | diff - benchmarks/batch-221-split-residual-replay.json
```
