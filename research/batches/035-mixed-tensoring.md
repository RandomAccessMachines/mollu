# Batch 035 use invariant tensoring where the standard path failed

Batch 034's scale was correct but the second reduction lost
exactness in all four draws. Keep the first standard tensoring
at level 3. Use BFV tensoring at level 2, and check both choices
for the final level-1 tensoring. Change only Q1 in the Batch 034
chain to a 38-bit NTT-compatible prime satisfying
`Q0*Q1*Q2 ≡ -1 mod T`. Keep the same input and output contract,
short selectors, actual three drops and all other parameters.

The first reduction leaves scale one because Q3 is two modulo T.
At level 2, the invariant product at scale one has scale one
because the prefix is minus one modulo T. The second drop
again leaves scale one. The final tensoring uses its real scale,
and the same public alignment rule handles that scale before
the selector. Check every intermediate and final lane.

Four fresh draws per candidate schedule. Do not infer a noise
guarantee or speed from passing. Only an exact schedule can
advance to a comparison against CKKS on the new common primes.
