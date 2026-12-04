# Batch 291 · Compact high auxiliary basis for the fixed factors

This record preserves the exploratory contract and frozen exact seed
from the local B291 scout, after B290's rounding attribution. The
continuous relaxation used the public gain floor, the fixed B281
q0/q1 endpoints, the B289 factor schedule, F24 and inverse output
2³³. It searched left factor scales 2¹⁸ through 2²¹ and maximized
the minimum of the leading and upper factor post-drop scales and
the three power scales. It used logarithms of the distinct-prime
subset floors and the actual strict-guard shapes. Treat that solver
as a proposal generator. The archived experiment does not depend on
SciPy or use a relaxed solution as feasibility evidence. The scratch
relaxation and the four-bit-width variant were recorded with SHA-256
`647d2026b49126105c1a1bca6061064e6b1398db60bcc66d9b4b885b55d7978f`
and `8c08bce49987dc053f1581e42ca64f39db890ffa47391804781601a984a2f7ce`.

Retain the actual B284 q0, q1 and CtS-only q14 and set the high P to
the largest unused splitting prime at most floor(P0/16). Keep the B281
producer and its low basis outside this change. Fix the left scale to
2²⁰ and the right to T·q9/2²⁰, where the common cosine scale satisfies
`T⁸=2²⁴·q6·q7²·q8⁴`. Fix q2, q3, q4, and q6 through q9 to the exact
recorded scout values. Derive the least valid splitting q5 for the
strict inverse guards. Enumerate the original 1,500 proposals for q10
through q13 using Python `Random(20261204)`, centers
`(23.13,21.566,21.566,26.433)`, and one `uniform(-.32,.19)` draw per
coordinate. Convert each proposal to the first unused compatible
splitting prime at or above `ceil(2**proposed_log)`. This numerical
rule generates the roster. For selection, use exact distinctness,
prime and QP checks, the strict scalar guards and the rational
eighth-power objective on the seven stated scales. Require a score
of at least 2²⁰ as in the original finite scout and keep the earliest
row in a tie. The archived seed SHA from before the phase test is
`b4af45b4bd07361f844e71ca901303a1de5a15f9dc20fdb28b76e95d7738fd16`.

Freeze the selected seed, twenty B285 chart points, B286's encoded
public zero-mask phase, the B289 exact factor coefficients, and the
degree-15 F40 suffix. Model the two degree-14 factor evaluations,
their product and the three double angles by exact degree-64
negacyclic coefficients and centered rescaling. Use directed
enclosures for multiplier integers and slot decoding. Apply the
unchanged F40 polynomial in ideal arithmetic and keep the 5e-4
terminal gate. Report a directed bound on the sine magnitude in the
41/64 guard. An ideal inverse error witness above the gate closes
this fixed public seed before key issuance. The original numeric
scratch receipt SHA is
`b11fa3c4ad1ff2947f8b1221f6a761d06783fccc4186a25ba08276f2395fd4fc`.

For attribution, separately evaluate the ideal factored cosine,
three double angles and inverse on the same encoded and shifted
input. This diagnostic changes neither the selected seed nor the
reported gate. It distinguishes input conditioning from additional
error introduced by integer scalar encoding and centered rescaling.
The experiment provides no realized high key, native timing or
security normalization. [B289 factor geometry](289-factor-product.md)
· [B290 local rounding attribution](290-factor-attribution.md)
