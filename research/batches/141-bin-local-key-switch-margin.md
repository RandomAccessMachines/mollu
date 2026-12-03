# Batch 141 · Restore the relative switching margin

Freeze after the two B140 receipts. The widened Q profile
lowered the occupied weighted residual from 2,972 to 164,
but its head gather raised the pre-mask residual to 13,676.
The Q0/P ratio increased from approximately one-half to
sixteen. The next direct pilot holds the B140 headroom Q
basis fixed and sets P to `1152921504607338497`, the first
splitting prime above `2^60`. This restores Q0/P to about
one-half at the existing limb count. Keep F25, the head-fast
layout, signed mask, issuer scales, release and accuracy
contracts. Use the B132 repeated warmup and occupied packet
under one fresh key draw. Verify each stage against the
exact plaintext oracle before interpreting any performance.

If the direct control passes, evaluate the same circuit with
a composed two-key lookup and reduction. With `R=Rot512`
and `G=Rot2048=R^4`, form four successive baby positions
using `R`. For giant position `i`, use signed centered Q
lifts of the diagonals `G^(-i) D_(4i+j)`, where `D_s` is
the direct lookup diagonal. Evaluate the four giant groups
by Horner in `G`. After the high selection and first rescale,
apply `(I+R+R²+R³)(I+G+G²+G³)` by two four-term Horner sums.
This keeps only the two Q2 lookup Galois keys. The Q1 stencil
and Q0 head gather, mask and broadcast are unchanged. Keep
the two evaluator banks separate when reporting serialized
sizes. This composition or its wider basis can change the
observed error law.

The direct and composed checks are untimed diagnostics. A
passing composed path permits a fresh paired CPU comparison
with the B137 paired-complex control. Count issued input,
returned ciphertexts, public operands and key union
separately. A key saving does not remove packet and release
costs. Document amortization and the distinct Q/P and issuer
contracts before advancing an application claim.

[B140 mask](140-compact-head-mask.md) ·
[Halevi–Shoup, §6.3](https://www.shoup.net/papers/matmul.pdf#page=15)
