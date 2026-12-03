# Batch 133 · One rotation for four coefficient lanes

Recorded 2026-12-03 KST after independent exact screening,
before a native four-lane implementation. A single source
orbit can carry all four cubic coefficients at degree 2,048
if the rotation displacement is in steps of four. Quantize
the ordinary short input phase at `2^54` instead of `2^53`.
Adjust the public body offset from `−2^52` to `−2^53` so
the ideal coarse chart is `gap_word >> 36`. Fill `L[4i+k]`
with table coefficient `k` at the row selected by `2i` in
the old fine chart. The same indexing holds under the
negacyclic wrap. Widening all four lanes without changing
the rounding grid would misalign half the rotations.

Each table/sign boundary is even in the original chart.
For each signed nominal address, the distinct table rows
in a coarse radius `r` are exactly those of the prior fine
radius `2r`. Radius five therefore keeps the B129 finite
window. A broader window could reduce chart escapes, but
the numeric gate must be checked again. Score the archived
B109 nine-pair envelope and the original B129 held-out
sample at the same shift 27 for radii five to eight.

Four projected lanes need 64 source grades of degree 32
with four offsets 0, 64, 128 and 192 modulo 256 in the same
degree-8,192 target. The embedding uses `Y=Z^256` in the
same degree-128 small mask ring. There is one result
gadget per head and field, with weights at `f−64k`.
The switch bank doubles from 32 to 64 rows, and there are
half as many rotations and lowerings. Dense row contractions
are unchanged. Test static byte counts and price a rotation-
only time estimate using the measured B131 lookup CPU per
rotation. That estimate assumes an unchanged cost per rotation
and is not a hardware lower bound.

## Outcome

All 2,048 signed charts give the exact fine/coarse row-set
equivalence for radii five through eight. The nine-pair
B109 fixture passes at radius eight, with maximum error
0.000425106. The `(212,292)` held-out pair fails already
at six on feature 37. Its centered interval at denominator
`2^30` is `[75323655,75370500]`, with exact maximum error
`18419040576463/36028797018963968`, about 0.0005112311.
The lower endpoint is attained by the eight offsets
`[-6,6,-3,3,-6,6,2,-1]`. Radius five matches the archived
full-grid B129 envelope. [Witness](../../benchmarks/batch-133-radius-6-witness.json)

The B131 lookup stage costs 1,384.369 ms for 32 rotations.
With the same per-rotation cost, 16 rotations alone would
take 692.184 ms against the measured B132 single-query
online median 390.460 ms. The four-lane construction would
issue 17,349,368 prepared bytes and require 16,783,360 bytes
of projected switch rows before its rotation key. Do not
run another native confirmation with the unchanged rotation
mechanism. The address result is exact finite evidence.
The costs are conditional accounting, with native four-lane
precision and performance unmeasured.
[Screen replay](../../benchmarks/batch-133-four-lane-screen.json)
