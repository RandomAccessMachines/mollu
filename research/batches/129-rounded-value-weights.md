# Batch 129 · Round prepared value weights before CRT

Frozen 2026-12-03 KST after B128's encrypted two-field
result and before computing the profile sweep. The existing
prepared fold exactly carries an integer numerator at
denominator `2^57`. The final real contract is maximum
absolute feature error `5e-4`. Test whether preparing
less precise right operands can reduce the CRT width of
the real output while keeping that contract.

For head `h`, feature `f`, derivative lane `k`, let
`W[h,f,k] = D[h,f] G[h]^k 2^(9(3-k))` be the archived
right weight and `a[h,k]` the left table word. Let `M`
be the sum of unrounded encrypted mean contributions.
Use one public `r` and `R=2^r`, with `0≤r≤43`. Issue
`nearest_even(W/R)` in place of `W`, and issue `M/R`.
The mean divides exactly. Interpret the sum at denominator
`2^(57-r)`. Keep the left table unchanged. If the rounded
integer is `S_r` and the old one is `S_0`, then

`R S_r − S_0 = Σ_(h,k) a[h,k] · (R nearest_even(W[h,f,k]/R) − W[h,f,k])`.

The local rounding term is at most `R/2` in magnitude.
The triangle bound is uniform in the right operand and is
at most `R · 2^18 / 2^57` in real units for the frozen table
if its maximum row one-norm is `2^16`. Confirm that norm
exactly. Also evaluate the sharper phase-independent
enclosure that uses the actual rounded right weights of
the finite public fixture. Bound each head's minimum and
maximum over every single address within ten steps of the
nominal. The head choices are independent in the enlarged
finite domain. Their sum extrema are attained by choosing the
individual extremizers. Never assume probabilistic address
or input independence.

Sweep the integer shifts `0…43` on all nine archived B109
model token pairs and all 64 features. Use the union of both
archived key-block fixture cases, deduplicating only identical
public value-and-reference tuples. Compare the exact
rational evaluated interval with the archived binary64 target
for every feature. Report separately the unrounded baseline,
the exact additional rounding error, and the final approximation
error. The finite sweep selects one public shift minimizing the
required centered CRT modulus `2 max |S_r| + 1` among profiles
passing `5e-4`. Prefer the smaller rounding shift on equal
requirements. Also retain the largest shift with the uniform
triangle certificate composed with the unrounded maximum error.
All bounds are for the declared clear finite model and its
archived binary64 targets. This is not an encrypted accuracy or
security certificate.

For the selected width compare feasible pairs of distinct
Lattigo-compatible small fields `p ≡ 1 (mod 16)`. Check if
two disjoint pairs at the prior narrow product cap 29,041
could cover the new width. Record the exact smallest maximum
bundle product in that two-pair class or its absence under
the cap. This counts output range only. The underlying
cryptographic error still has to be tested separately.

[B107 full-model width](107-modular-attention-width.md) ·
[B109 prepared value fixture](109-modular-value.md) ·
[B128 encrypted comparator](128-deep-bundled-value.md)

## Outcome

The frozen nine-pair sweep has 576 output positions and admits
every independent address choice within the window. Shift 28
minimizes the centered CRT requirement among its passing profiles.
It needs modulus 1,006,300,641 instead of 270,110,166,940,222,317
at shift zero. The maximum final approximation error is
0.000475950367. The additional rounding error alone peaks at
0.000266304923. The evidence for the pass is direct exact
comparison with the finite binary64 references. The simpler
uniform row-norm triangle bound only qualifies shifts through 26.

A new pair `(432,141)`, feature 37, falsifies shift 28 on the
larger public model domain. Its eight-head admissible interval
gives exact peak error `19976711941049/36028797018963968`,
approximately 0.000554465139. The standalone witness replay
enumerates every combination of the eight heads' bins.
[Held-out witness](../../benchmarks/batch-129-held-out-witness.json)

The checkpoint-dependent scan used all 262,144 ordered pairs,
all 64 features and all combinations of local addresses. It
encloses the error against the realized binary64 model outputs.
At shift 27 the outward maximum is 0.000488051386, with exact
integer range `[-1532403066,1176895488]`. The centered CRT product
3,064,806,133 suffices, a 32-bit requirement compared with the
59-bit unrounded requirement. Shift 28 fails with maximum
0.000576404304. These compare rounded clear integer outputs with
the binary64 implementation target. They give no noise margin
for the encrypted residue computation itself.
[Nine-pair sweep](../../benchmarks/batch-129-rounded-value-weights.json) ·
[Full grid at shift 27](../../benchmarks/batch-129-full-grid-r27.json) ·
[Full grid at shift 28](../../benchmarks/batch-129-full-grid-r28.json)

Two carriers each bounded by the validated B128 product 29,041
can provide at most 843,379,681 residues, so even the nine-pair
shift-28 width needs a larger carrier or another field group.
The exact minimax two-pair carrier for the nine-pair width is
32,689 with `(17,1873)` and `(97,337)`. Its large plaintext
prime is a reason to screen prepared scalar magnitude before
an encrypted evaluation. At the robust shift 27, `(193,337)`
and `(241,257)` cover the full range with carrier products
65,041 and 61,937 and no prime above 337. Both carriers exceed
the tested B128 product. The costs and precision of their
encrypted execution remain open.
